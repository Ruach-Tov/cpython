"""Pool logical programs for the earlier guarded two-input module frontend."""
import ast

import frontend
from unified import Plan, _unified


def describe(fn):
    """Recognize a final truth test in the same representation as the operands."""
    plain = frontend.describe(fn)
    if plain is not None:
        return (*plain, None)
    match fn.body:
        case [ast.Return(ast.Call(ast.Name('sum'), [ast.GeneratorExp(_, [loop])], []))] if loop.ifs:
            pass
        case _:
            return
    predicate = loop.ifs.pop()
    try:
        desc = frontend.describe(fn)
    finally:
        loop.ifs.append(predicate)
    if desc is None:
        return
    arg, (_, kind, *rest) = desc
    row = loop.target.id
    if kind != 'json':
        match predicate:
            case ast.Call(ast.Name('int'), [inner], []):
                predicate = inner
            case _:
                return
    match predicate:
        case ast.Subscript(base, ast.Constant(str(name))) if kind != 'xml_children':
            if not frontend.matches(base, row+'.attrib' if kind == 'xml_attributes' else row):
                return
        case ast.Call(method, [ast.Constant(str(name))], []) if kind == 'xml_children':
            if not name.isidentifier() or not frontend.matches(method, row+'.findtext'):
                return
        case _:
            return
    if name:
        return (*desc, name)


def load(source, path='<shared>'):
    tree = ast.parse(source, path)
    ns = {'__name__': 'shared_demo'}
    pool = {}
    bindings = {}

    def attempt(binding, kind, doc):
        if frontend.guard(ns, kind, doc):
            result = binding.native(doc)
            if result is not NotImplemented:
                return result[0]
        return None  # Leave original library semantics to the original body.

    for fn in tree.body:
        if not isinstance(fn, ast.FunctionDef):
            continue
        desc = describe(fn)
        if desc is None:
            continue
        arg, (wire, kind, a, b, record), predicate = desc
        if not a or not b or (kind.startswith('xml') and not record):
            continue
        key = (wire, a, b, predicate)
        if key not in pool:
            names = [a, b]
            if predicate is not None and predicate not in names:
                names.append(predicate)
            guard_slot = names.index(predicate) if predicate is not None else -1
            edges = tuple((0, name, i) for i, name in enumerate(names))
            try:
                pool[key] = Plan(tuple((n,) for n in names), edges, wire,
                                 _unified.compile(edges, wire, guard_slot), guard_slot)
            except UnicodeEncodeError:
                continue
        plan = pool[key]
        if kind == 'json':
            binding = plan.json()
        elif kind == 'csv':
            binding = plan.csv()
        else:
            binding = plan.xml(record, plan.paths if kind == 'xml_attributes' else ())
        bindings[fn.name] = binding
        name = '.unified.' + str(len(ns))
        ns[name] = lambda doc, f=binding, k=kind: attempt(f, k, doc)
        call = ast.Call(ast.Name(name, ast.Load()), [ast.Name(arg, ast.Load())], [])
        test = ast.Compare(ast.NamedExpr(ast.Name('.answer', ast.Store()), call),
                           [ast.IsNot()], [ast.Constant(None)])
        guard = ast.If(test, [ast.Return(ast.Name('.answer', ast.Load()))], [])
        fn.body.insert(0, ast.copy_location(guard, fn.body[0]))
    exec(compile(ast.fix_missing_locations(tree), path, 'exec', dont_inherit=True), ns)
    return ns, bindings
