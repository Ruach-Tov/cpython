"""Pool logical programs for the earlier guarded two-input module frontend."""
import ast

import frontend
from unified import Plan, _unified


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
        desc = frontend.describe(fn)
        if desc is None:
            continue
        arg, (wire, kind, a, b, record) = desc
        if not a or not b or (kind.startswith('xml') and not record):
            continue
        key = (wire, a, b)
        if key not in pool:
            edges = ((0, a, 0), (0, b, 1))
            try:
                pool[key] = Plan(((a,), (b,)), edges, wire, _unified.compile(edges, wire))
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
