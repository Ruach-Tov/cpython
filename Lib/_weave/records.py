"""Recognize closed, single-pass integer reductions in the main script."""
import ast
import keyword
import sys
from types import ModuleType

from .explain import report

_SUM = sum
_OPS = {ast.Add: '+', ast.Sub: '-', ast.Mult: '*'}


def field(node, row):
    match node:
        case ast.Subscript(ast.Name(name), ast.Constant(key)) if name == row:
            # Core parses operands as identifiers. Never interpolate source
            # fragments or let identifier normalization change a key.
            if (type(key) is str and key.isascii() and key.isidentifier()
                    and not keyword.iskeyword(key)):
                return key


def reduction(fn):
    args = fn.args
    if (len(args.args) != 1 or args.posonlyargs or args.kwonlyargs or
            args.vararg or args.kwarg or args.defaults or fn.decorator_list or
            fn.type_params or args.args[0].annotation or fn.returns):
        return
    param = args.args[0].arg
    body = fn.body
    local = None
    if len(body) in (2, 4):
        match body[0]:
            case ast.Assign([ast.Name(name)], value):
                local, source = name, value
                body = body[1:]
            case _:
                return
    match body:
        case [ast.Return(ast.Call(ast.Name('sum'), [ast.GeneratorExp(
                item, [ast.comprehension(ast.Name(row), iterable, [], 0)])], []))]:
            uses_sum = True
            names = [param, row, 'sum']
        case [ast.Assign([ast.Name(acc)], ast.Constant(zero)),
              ast.For(ast.Name(row), iterable,
                      [ast.AugAssign(ast.Name(target), ast.Add(), item)], []),
              ast.Return(ast.Name(result))]:
            if type(zero) is not int or zero != 0 or not acc == target == result:
                return
            uses_sum = False
            names = [param, row, acc]
        case _:
            return
    if local is not None:
        if not isinstance(iterable, ast.Name) or iterable.id != local:
            return
        names.append(local)
        iterable = source
    match iterable:
        case ast.Name(name) if name == param:
            kind = 'dict'
        case ast.Call(ast.Attribute(ast.Name('json'), 'loads'), [ast.Name(name)], []) if name == param:
            names.append('json')
            kind = 'json'
        case _:
            return
    if len(set(names)) != len(names):
        return
    if isinstance(item, ast.BinOp):
        left, right = field(item.left, row), field(item.right, row)
        op = _OPS.get(type(item.op))
        if left and right and op:
            return kind, left + op + right, uses_sum
    elif key := field(item, row):
        return kind, key, uses_sum


def decoder_guard():
    # As in the original import experiment, snapshot before user code runs.
    import json
    loads = json.loads
    code = loads.__code__
    defaults = loads.__kwdefaults__.copy()
    decoder = json._default_decoder
    cls = json.JSONDecoder
    decode, raw_decode = cls.decode, cls.raw_decode
    scan = decoder.scan_once

    def unchanged(module):
        return (module is json and type(module) is ModuleType
                and vars(module).get('loads') is loads and loads.__code__ is code
                and loads.__kwdefaults__ == defaults
                and vars(module).get('_default_decoder') is decoder
                and type(decoder) is cls and vars(module).get('JSONDecoder') is cls
                and vars(cls).get('decode') is decode
                and vars(cls).get('raw_decode') is raw_decode
                and 'decode' not in vars(decoder) and 'raw_decode' not in vars(decoder)
                and vars(decoder).get('scan_once') is scan)
    return unchanged


def recognize(fn, location):
    spec = reduction(fn)
    if spec is None:
        return
    kind, expression, uses_sum = spec
    check_decoder = decoder_guard() if kind == 'json' else None
    binding = None

    def decline(reason):
        if location:
            report(location, f'original Python | {reason}')

    def run(data):
        nonlocal binding
        if binding is False or sys.gettrace() or sys.getprofile():
            return None
        frame = sys._getframe(1)
        ns, builtins = frame.f_globals, frame.f_builtins
        del frame
        if uses_sum and ns.get('sum', builtins.get('sum')) is not _SUM:
            return decline('changed sum')
        if check_decoder:
            if (type(data) is not str or not check_decoder(ns.get('json'))
                    or not data[:64].lstrip(' \r\t\n').startswith('[')):
                return decline('JSON input or decoder guard')
        elif type(data) not in (list, tuple):
            return decline('record input guard')
        if binding is None:
            from . import core
            try:
                binding = core.compile(expression).bind(kind, 'sum')
            except (ImportError, ValueError, SyntaxError, NotImplementedError):
                binding = False
                return decline('Core unavailable or unsupported expression')
        # Binding.__call__ coerces fields with int() on replay. Only the
        # original statements can preserve arbitrary Python operands here.
        try:
            value = binding.native(data)
        except (ValueError, OverflowError, RecursionError):
            return decline('reader error')
        if value is NotImplemented:
            return decline('record guard')
        if location:
            report(location, f'Core {kind} -> sum | inferred {expression}')
        return value
    return run
