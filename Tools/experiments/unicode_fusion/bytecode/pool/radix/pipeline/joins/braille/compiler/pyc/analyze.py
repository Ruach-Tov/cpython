"""Static side of the character-plan compiler. Only used on a cache miss."""
import ast
import types

from derive import Unsupported, call, direct, name, need, returned


def consumer(params, body):
    need(len(params)==2)
    obj, sep = params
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
    src = loop.iter
    reverse = isinstance(src,ast.Call)
    if reverse:
        need(name(call(src,1),'reversed'))
        src = src.args[0]
    return 'render',direct(src,obj),reverse


def producer(params, body):
    need(len(params)==1 and body and isinstance(body[-1],ast.Return))
    obj = params[0]
    expr = body[-1].value
    helper = option = marker = None
    named = []
    if isinstance(expr,ast.Call) and not name(expr.func,'chr'):
        need(isinstance(expr.func,ast.Name) and len(expr.args)==1)
        helper = expr.func.id
        for kw in expr.keywords:
            field = direct(kw.value,obj)
            if kw.arg is None:
                need(option is None)
                option = field
            else:
                named.append((kw.arg,field))
        expr = expr.args[0]
    if len(body)==2:
        need(isinstance(expr,ast.Name) and expr.id!=obj)
        stmt = body[0]
        if isinstance(stmt,ast.If):
            marker = direct(stmt.test,obj)
            need(len(stmt.orelse)==1)
            stmt = stmt.orelse[0]
        need(isinstance(stmt,ast.Assign) and len(stmt.targets)==1 and name(stmt.targets[0],expr.id))
        expr = stmt.value
    else:
        need(len(body)==1)
    need(name(call(expr,1),'chr'))
    arg = expr.args[0]
    need(isinstance(arg,ast.BinOp) and isinstance(arg.op,ast.Add))
    constant, field = arg.left,arg.right
    if isinstance(field,ast.Constant):
        constant,field = field,constant
    need(isinstance(constant,ast.Constant) and type(constant.value) is int
         and 0 <= constant.value <= 0x10ffff)
    return 'glyph',direct(field,obj),constant.value,marker,helper,tuple(named),option


def identity(params, body):
    need(params and body and isinstance(body[0],ast.If))
    branch = body[0]
    need(name(returned(branch.body),params[0]))
    test = branch.test
    tests = test.values if isinstance(test,ast.BoolOp) and isinstance(test.op,ast.And) else [test]
    guards = []
    for cond in tests:
        need(isinstance(cond,ast.Compare) and len(cond.ops)==1 and isinstance(cond.ops[0],ast.Is)
             and isinstance(cond.comparators[0],ast.Constant) and cond.comparators[0].value is None
             and isinstance(cond.left,ast.Name) and cond.left.id in params[1:])
        guards.append(cond.left.id)
    return 'identity',tuple(params),tuple(guards)


def describe(fn):
    a = fn.args
    need(not (a.posonlyargs or a.vararg or a.kwonlyargs or a.kwarg))
    params = [p.arg for p in a.args]
    body = fn.body[1:] if ast.get_docstring(fn,clean=False) is not None else fn.body
    if fn.name=='__str__':
        return producer(params,body)
    if len(params)==1 and len(body)==1 and isinstance(body[0],ast.Return):
        return 'get',direct(body[0].value,params[0])
    if body and isinstance(body[0],ast.If):
        return identity(params,body)
    need(not fn.decorator_list)
    return consumer(params,body)


class Boundary(ast.NodeTransformer):
    """Fuse only literal strip arguments. Preserve len-before-receiver order."""
    def __init__(self):
        self.used = set()

    def visit_FunctionDef(self, node):
        # Do not rewrite annotations (including postponed string forms).
        for statement in node.body:
            self.visit(statement)
        return node

    visit_AsyncFunctionDef = visit_FunctionDef

    def visit_AnnAssign(self, node):
        if node.value:
            node.value = self.visit(node.value)
        return node

    def visit_Call(self, node):
        self.generic_visit(node)
        if not (name(node.func,'len') and len(node.args)==1 and not node.keywords):
            return node
        inner = node.args[0]
        if not (isinstance(inner,ast.Call) and isinstance(inner.func,ast.Attribute)
                and inner.func.attr in ('strip','rstrip','lstrip')
                and not inner.keywords and len(inner.args)<=1):
            return node
        if inner.args:
            c = inner.args[0]
            if not (isinstance(c,ast.Constant) and (c.value is None or
                    (type(c.value) is str and len(c.value)==1))):
                return node
        op = inner.func.attr
        self.used.add(op)
        helper = ast.copy_location(ast.Name('_weave_length_'+op,ast.Load()),node)
        return ast.copy_location(ast.Call(helper,[node.func,inner.func.value,*inner.args],[]),node)


def lower(source, path, tag):
    # Conservative throughput filter. Unusual syntax can miss optimization.
    boundaries = b'len' in source and b'strip' in source and b'_weave_' not in source
    if not (boundaries or (b'chr' in source and b'__str__' in source) or
            (b'join' in source and b'map' in source) or
            b'property' in source or b'is None' in source):
        return compile(source,path,'exec',dont_inherit=True)
    tree = ast.parse(source,path)
    records = {}
    # Only ordinary top-level classes/functions. Leave nested scopes alone.
    for item in tree.body:
        nodes = item.body if isinstance(item,ast.ClassDef) else (item,)
        for fn in nodes:
            if not isinstance(fn,ast.FunctionDef):
                continue
            try:
                desc = describe(fn)
            except Unsupported:
                continue
            line = (fn.decorator_list or [fn])[0].lineno
            if desc[0]=='render':
                if not isinstance(item,ast.ClassDef):
                    continue
                key = f'_weave_site_{line}'
                tmp = '_weave_result'
                obj,sep = [p.arg for p in fn.args.args]
                if b"_weave_" in source or not obj.isidentifier() or not sep.isidentifier():
                    continue
                # Retain the original return statement as the slow path.
                guard = ast.parse(f'if ({tmp} := {key}({obj}, {sep})) is not None: return {tmp}')
                ast.increment_lineno(guard,fn.body[-1].lineno-1)
                fn.body[-1:-1] = guard.body
                desc += (key,)
            records[(fn.name,line)] = desc
    if boundaries:
        lower_lengths = Boundary()
        lower_lengths.visit(tree)
        if lower_lengths.used:
            records[None] = tuple(sorted(lower_lengths.used))
    code = compile(tree,path,'exec',dont_inherit=True)
    if not records:
        return code

    sites = list(records.get(None,()))
    def attach(c):
        consts = tuple(attach(x) if type(x) is types.CodeType else x for x in c.co_consts)
        desc = records.get((c.co_name,c.co_firstlineno))
        if desc:
            consts += ((tag,desc),)
        if all(a is b for a,b in zip(consts,c.co_consts)) and len(consts)==len(c.co_consts):
            return c
        result = c.replace(co_consts=consts)
        if desc and desc[0]=='render':
            sites.append(result)
        return result
    code = attach(code)
    if sites:
        code = code.replace(co_consts=code.co_consts+((tag,tuple(sites)),))
    return code
