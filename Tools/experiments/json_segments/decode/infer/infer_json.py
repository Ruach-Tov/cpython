"""Opt-in import compiler for trusted modules on the experimental decoder."""
import ast
import builtins
from copy import deepcopy
from functools import lru_cache
from importlib.machinery import PathFinder, SourceFileLoader
from importlib.util import cache_from_source, source_hash
from importlib import _bootstrap_external as ext
import json
import os
import sys
from types import ModuleType

from projection import compile_projection
from reduction import compile_sum_products

# Bind the standard runtime before importing any target modules.
_LOADS = json.loads
_CODE = _LOADS.__code__
_DEFAULTS = _LOADS.__kwdefaults__.copy()
_DECODER = json._default_decoder
_SCAN = _DECODER.scan_once
_DECODE = json.JSONDecoder.decode
_RAW = json.JSONDecoder.raw_decode
_SUM = builtins.sum
_RUNTIME = '.weave.json'
stats = dict(compiled=0, cached=0)
bind_projection = lru_cache(128)(compile_projection)
bind_sum = lru_cache(128)(compile_sum_products)


def eligible(doc, reduction):
    if type(doc) is not str or len(doc) < 1024:
        return False
    if doc[0] != '[' and not doc[:64].lstrip(' \t\n\r').startswith('['):
        return False
    if sys.gettrace() is not None or sys.getprofile() is not None:
        return False
    frame = sys._getframe(1)
    ns = frame.f_globals
    if ns.get('json') is not json or type(json) is not ModuleType:
        return False
    if reduction and ns.get('sum', frame.f_builtins.get('sum')) is not _SUM:
        return False
    return (builtins.sum is _SUM and vars(json).get('loads') is _LOADS
            and _LOADS.__code__ is _CODE and _LOADS.__kwdefaults__ == _DEFAULTS
            and vars(json).get('_default_decoder') is _DECODER
            and type(_DECODER) is json.JSONDecoder
            and vars(_DECODER).get('scan_once') is _SCAN
            and 'decode' not in vars(_DECODER) and 'raw_decode' not in vars(_DECODER)
            and json.JSONDecoder.decode is _DECODE and json.JSONDecoder.raw_decode is _RAW)


def name(node, ident):
    return isinstance(node, ast.Name) and node.id == ident


def field(node, row):
    if (isinstance(node, ast.Subscript) and name(node.value, row)
            and isinstance(node.slice, ast.Constant) and type(node.slice.value) is str):
        return node.slice.value
    return None


def reads(node, row):
    key = field(node, row)
    if key is not None:
        return (key,)
    if isinstance(node, ast.Tuple):
        parts = [reads(item, row) for item in node.elts]
    elif isinstance(node, ast.BinOp) and isinstance(node.op, (ast.Mult, ast.Add, ast.Sub)):
        parts = [reads(node.left, row), reads(node.right, row)]
    else:
        return None
    if all(parts):
        return tuple(k for part in parts for k in part)


def runtime(method, *args):
    attr = ast.Attribute(ast.Name(_RUNTIME, ast.Load()), method, ast.Load())
    return ast.Call(attr, list(args), [])


def lower_function(fn):
    # A closed data flow. At most one local can hold the array, and its
    # only use must be the iterator of a single eager consumer.
    args = fn.args
    params = args.posonlyargs + args.args
    if (len(params) != 1 or args.kwonlyargs or args.vararg or args.kwarg
            or fn.decorator_list or fn.type_params):
        return
    doc = params[0].arg
    if doc in ('json', 'sum'):
        return
    body = fn.body[1:] if ast.get_docstring(fn) is not None else fn.body
    if len(body) not in (1, 2) or not isinstance(body[-1], ast.Return):
        return
    result = deepcopy(body[-1])
    expr = result.value
    reduction = (isinstance(expr, ast.Call) and name(expr.func, 'sum')
                 and len(expr.args) == 1 and not expr.keywords)
    comp = expr.args[0] if reduction else expr
    if not isinstance(comp, ast.ListComp) and not (reduction and isinstance(comp, ast.GeneratorExp)):
        return
    if len(comp.generators) != 1:
        return
    loop = comp.generators[0]
    if loop.ifs or loop.is_async or not isinstance(loop.target, ast.Name):
        return
    source = loop.iter
    if len(body) == 2:
        assign = body[0]
        if (not isinstance(assign, ast.Assign) or len(assign.targets) != 1
                or not isinstance(assign.targets[0], ast.Name)
                or assign.targets[0].id in (doc, 'json', 'sum')
                or not name(source, assign.targets[0].id)):
            return
        source = assign.value
    if not (isinstance(source, ast.Call) and isinstance(source.func, ast.Attribute)
            and name(source.func.value, 'json') and source.func.attr == 'loads'
            and len(source.args) == 1 and name(source.args[0], doc) and not source.keywords):
        return
    row = loop.target.id
    keys = reads(comp.elt, row)
    if not keys:
        return
    arg = ast.Name(doc, ast.Load())
    elt = comp.elt
    if (reduction and isinstance(comp, ast.GeneratorExp) and isinstance(elt, ast.BinOp)
            and isinstance(elt.op, ast.Mult) and field(elt.left, row) is not None
            and field(elt.right, row) is not None):
        plan = runtime('bind_sum', *map(ast.Constant, keys))
        result.value = ast.Call(plan, [arg], [])
    else:
        plan = runtime('bind_projection', ast.Constant(tuple(dict.fromkeys(keys))))
        loop.iter = ast.Call(plan, [arg], [])
    guard = runtime('eligible', arg, ast.Constant(reduction))
    branch = ast.copy_location(ast.If(guard, [result], []), body[0])
    fn.body.insert(len(fn.body) - len(body), branch)


def lower(data, path):
    tree = ast.parse(data, path)
    for node in tree.body:
        if isinstance(node, ast.FunctionDef):
            lower_function(node)
    return compile(ast.fix_missing_locations(tree), path, 'exec', dont_inherit=True)


class Loader(SourceFileLoader):
    def get_code(self,fullname):
        path = self.get_filename(fullname)
        data = self.get_data(path)
        digest = source_hash(data)
        cache = cache_from_source(path,optimization='weavejson2co'+str(sys.flags.optimize))
        self.cache = cache
        try:
            blob = self.get_data(cache)
            details = dict(name=fullname,path=cache)
            if ext._classify_pyc(blob,fullname,details)!=3:
                raise ImportError
            ext._validate_hash_pyc(blob,digest,fullname,details)
            code = ext._compile_bytecode(memoryview(blob)[16:],fullname,cache,path)
        except (OSError, ImportError, EOFError, ValueError, TypeError):
            code = lower(data, path)
            stats['compiled'] += 1
            if not sys.dont_write_bytecode:
                self.set_data(cache,ext._code_to_hash_pyc(code,digest,checked=True))
        else:
            stats['cached'] += 1
        return code

    def exec_module(self,module):
        code = self.get_code(module.__name__)
        module.__spec__.cached = self.cache
        vars(module)[_RUNTIME] = sys.modules[__name__]
        exec(code,vars(module))


class Finder:
    def __init__(self,*roots):
        self.roots = tuple(os.path.realpath(p)+os.sep for p in roots)

    def find_spec(self,fullname,path=None,target=None):
        spec = PathFinder.find_spec(fullname,path,target)
        if spec and type(spec.loader) is SourceFileLoader:
            origin = os.path.realpath(spec.origin)
            if (origin.startswith(self.roots) and
                    not origin.startswith(os.path.dirname(os.path.realpath(__file__)) + os.sep)):
                spec.loader = Loader(fullname,spec.origin)
        return spec


def enable(*roots):
    finder = Finder(*roots)
    sys.meta_path.insert(sys.meta_path.index(PathFinder),finder)
    return finder
