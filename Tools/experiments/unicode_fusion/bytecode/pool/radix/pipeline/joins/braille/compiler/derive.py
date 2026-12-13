"""Lower a small, checked subset of ordinary Python methods to character plans."""
import ast
import sys
import types
from pathlib import Path
from _charplan import emit


class Unsupported(Exception):
    pass


def need(test):
    if not test:
        raise Unsupported


def name(expr, text):
    return isinstance(expr, ast.Name) and expr.id == text


def returned(body):
    need(len(body) == 1 and isinstance(body[0], ast.Return))
    return body[0].value


def direct(expr, obj):
    need(isinstance(expr, ast.Attribute) and name(expr.value, obj))
    need(not expr.attr.startswith('__'))
    return expr.attr


def call(expr, count):
    need(isinstance(expr, ast.Call) and not expr.keywords and len(expr.args)==count)
    return expr.func


def codes(code):
    yield code
    for item in code.co_consts:
        if type(item) is types.CodeType:
            yield from codes(item)


class Analysis:
    def __init__(self):
        self.checks = []
        self.files = {}

    def function(self, fn, arity=None):
        need(type(fn) is types.FunctionType and not fn.__closure__)
        code = fn.__code__
        need(not (code.co_flags & (0x20 | 0x80 | 0x200)))  # synchronous, non-generator
        path = code.co_filename
        if path not in self.files:
            raw = Path(path).read_bytes()
            unit = compile(raw, path, 'exec', dont_inherit=True)
            self.files[path] = ast.parse(raw, path), list(codes(unit))
        tree, compiled = self.files[path]
        need(code in compiled)
        nodes = [n for n in ast.walk(tree) if isinstance(n,ast.FunctionDef)
                 and n.name==code.co_name and
                 (n.decorator_list or [n])[0].lineno==code.co_firstlineno]
        need(len(nodes)==1)
        node = nodes[0]
        args = node.args
        need(not (args.posonlyargs or args.vararg or args.kwonlyargs or args.kwarg))
        params = [a.arg for a in args.args]
        need(params == list(code.co_varnames[:code.co_argcount]))
        need(arity is None or len(params)==arity)
        body = node.body[1:] if ast.get_docstring(node) is not None else node.body
        defaults = fn.__defaults__
        self.checks.append(lambda: fn.__code__ is code and fn.__defaults__ is defaults)
        return params, body

    def binding(self, fn, symbol, expected):
        need(symbol not in fn.__code__.co_varnames and symbol not in fn.__code__.co_cellvars)
        scope, standard = fn.__globals__, fn.__builtins__
        def valid():
            return scope.get(symbol, standard.get(symbol)) is expected
        need(valid())
        self.checks.append(valid)

    def simple_class(self, cls):
        need(type(cls) is type)
        attrs = vars(cls)
        def valid():
            return (cls.__bases__ == (object,) and '__getattr__' not in attrs and
                    '__getattribute__' not in attrs)
        need(valid())
        self.checks.append(valid)

    def field(self, cls, expr, obj):
        key = direct(expr,obj)
        attrs = vars(cls)
        if key in attrs:
            prop = attrs[key]
            need(type(prop) is property)
            params, body = self.function(prop.fget,1)
            self.checks.append(lambda: attrs.get(key) is prop)
            slot = direct(returned(body),params[0])
        else:
            slot = key
        need(slot not in attrs)
        self.checks.append(lambda: slot not in attrs)
        return slot

    def consumer(self, owner, fn):
        (obj,sep), body = self.function(fn,2)
        outer = returned(body)
        need(direct(call(outer,1),sep)=='join')
        gen = outer.args[0]
        need(isinstance(gen,ast.GeneratorExp) and len(gen.generators)==1)
        loop = gen.generators[0]
        need(isinstance(loop.target,ast.Name) and not loop.ifs and not loop.is_async)
        row = loop.target.id
        need(row not in ('map','str'))
        join = call(gen.elt,1)
        need(isinstance(join,ast.Attribute) and join.attr=='join' and
             isinstance(join.value,ast.Constant) and join.value.value=='')
        mapped = gen.elt.args[0]
        need(name(call(mapped,2),'map') and name(mapped.args[0],'str') and name(mapped.args[1],row))
        self.binding(fn,'map',map)
        self.binding(fn,'str',str)
        src = loop.iter
        reverse = isinstance(src,ast.Call)
        if reverse:
            need(name(call(src,1),'reversed'))
            self.binding(fn,'reversed',reversed)
            src = src.args[0]
        grid = direct(src,obj)
        attrs = vars(owner)
        need(grid not in attrs)
        self.checks.append(lambda: grid not in attrs)
        return grid, reverse, obj, sep

    def identity(self, fn, invocation, cls, obj, required):
        # Match a helper whose first branch returns its first positional
        # parameter unchanged if each named input is None.
        need(isinstance(invocation.func,ast.Name) and len(invocation.args)==1)
        symbol = invocation.func.id
        helper = fn.__globals__.get(symbol)
        self.binding(fn,symbol,helper)
        params, body = self.function(helper)
        need(params and body and isinstance(body[0],ast.If))
        branch = body[0]
        need(name(returned(branch.body),params[0]))
        test = branch.test
        tests = test.values if isinstance(test,ast.BoolOp) and isinstance(test.op,ast.And) else [test]
        guards = set()
        for cond in tests:
            need(isinstance(cond,ast.Compare) and len(cond.ops)==1 and isinstance(cond.ops[0],ast.Is)
                 and isinstance(cond.comparators[0],ast.Constant) and cond.comparators[0].value is None
                 and isinstance(cond.left,ast.Name) and cond.left.id in params[1:])
            guards.add(cond.left.id)
        options = None
        for kw in invocation.keywords:
            slot = self.field(cls,kw.value,obj)
            if kw.arg is None:
                need(options is None)
                options = slot
            else:
                need(kw.arg in guards)
                required.append(slot)
                guards.remove(kw.arg)
        need(not guards)
        remaining = tuple(k for k in params[1:] if k not in {kw.arg for kw in invocation.keywords})
        defaults = helper.__defaults__ or ()
        need(all(params.index(k)>=len(params)-len(defaults) for k in remaining))
        return invocation.args[0], options, remaining if options else None

    def producer(self, cls):
        attrs = vars(cls)
        fn = attrs.get('__str__')
        (obj,), body = self.function(fn,1)
        self.checks.append(lambda: attrs.get('__str__') is fn)
        required = []
        need(body and isinstance(body[-1],ast.Return))
        expr = body[-1].value
        opt = allowed = None
        if isinstance(expr,ast.Call) and not name(expr.func,'chr'):
            expr,opt,allowed = self.identity(fn,expr,cls,obj,required)
        if len(body)==2:
            need(isinstance(expr,ast.Name) and expr.id!=obj)
            stmt = body[0]
            if isinstance(stmt,ast.If):
                required.append(self.field(cls,stmt.test,obj))
                need(len(stmt.orelse)==1)
                stmt = stmt.orelse[0]
            need(isinstance(stmt,ast.Assign) and len(stmt.targets)==1 and name(stmt.targets[0],expr.id))
            expr = stmt.value
        else:
            need(len(body)==1)
        need(name(call(expr,1),'chr'))
        self.binding(fn,'chr',chr)
        arg = expr.args[0]
        need(isinstance(arg,ast.BinOp) and isinstance(arg.op,ast.Add))
        constant, field = arg.left,arg.right
        if isinstance(field,ast.Constant):
            constant,field = field,constant
        need(isinstance(constant,ast.Constant) and type(constant.value) is int
             and 0 <= constant.value <= 0x10ffff)
        slots = (self.field(cls,field,obj), *required) + ((opt,) if opt else ())
        need(len(slots)<=16)
        return slots,constant.value,allowed


def compile_renderer(owner, method, cell):
    """Given the receiver type and a candidate cell type, return a callable."""
    original = getattr(owner,method)
    a = Analysis()
    try:
        a.simple_class(owner)
        a.simple_class(cell)
        grid,reverse,obj,sep = a.consumer(owner,original)
        slots,base,options = a.producer(cell)
        need(obj.isidentifier() and sep.isidentifier() and obj.isascii() and sep.isascii() and obj not in ('_dispatch',) and sep!='_dispatch')
    except (Unsupported,OSError,SyntaxError,ValueError):
        return original
    plan = (cell,slots,base,reverse,options)
    checks = tuple(a.checks)

    def dispatch(receiver, separator):
        if type(receiver) is owner and sys.gettrace() is None and sys.getprofile() is None:
            for check in checks:
                if not check():
                    break
            else:
                value = emit(plan,getattr(receiver,grid),separator)
                if value is not None:
                    return value
        return original(receiver, separator)

    # Parameter names come from the parsed function definition.
    ns = {'_dispatch':dispatch}
    exec(f'def render({obj}, {sep}): return _dispatch({obj}, {sep})',ns)
    render = ns['render']
    render.__defaults__ = original.__defaults__
    render.__weave_plan__ = plan
    return render
