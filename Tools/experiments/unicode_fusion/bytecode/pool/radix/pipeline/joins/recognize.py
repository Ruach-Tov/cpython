"""Opt-in AST lowering for return outer.join([inner.join(x).rstrip() for x in rows])."""
import ast
from types import ModuleType

from _weave_joins import attempt


def join(node):
    return (isinstance(node, ast.Call) and not node.keywords and len(node.args)==1
            and isinstance(node.func, ast.Attribute) and node.func.attr=='join'
            and isinstance(node.func.value, ast.Constant)
            and type(node.func.value.value) is str)


def match(expr):
    if not join(expr):
        return
    comp = expr.args[0]
    if not isinstance(comp, ast.ListComp) or len(comp.generators)!=1:
        return
    loop = comp.generators[0]
    if loop.ifs or loop.is_async or not isinstance(loop.target, ast.Name):
        return
    strip = comp.elt
    if not (isinstance(strip, ast.Call) and not strip.args and not strip.keywords
            and isinstance(strip.func, ast.Attribute) and strip.func.attr=='rstrip'):
        return
    inner = strip.func.value
    if join(inner) and isinstance(inner.args[0], ast.Name) and inner.args[0].id == loop.target.id:
        return loop, inner.func.value.value, expr.func.value.value


def compile_module(source, name, path='<weave>', enabled=True):
    tree = ast.parse(source, path)
    module = ModuleType(name)
    module.__file__ = path
    hits = []
    prefix = '_weave_join_'
    while prefix in ast.dump(tree):
        prefix += '_'
    helper = prefix + 'attempt'
    if enabled:
        setattr(module, helper, attempt)

    class Lower(ast.NodeTransformer):
        def visit_Return(self, node):
            plan = match(node.value)
            if not plan:
                return node
            loop, inner, outer = plan
            if isinstance(loop.iter, ast.Starred):
                return node
            hits.append(node.lineno)
            rows, result = prefix+'rows', prefix+'result'
            # Evaluate the input expression once, including on a guard miss.
            block = ast.parse(f"""
{rows} = None
{result} = {helper}({rows}, {inner!r}, {outer!r})
if {result} is not None:
    return {result}
""")
            ast.increment_lineno(block, node.lineno-1)
            block.body[0].value = loop.iter
            loop.iter = ast.copy_location(ast.Name(rows, ast.Load()), loop.iter)
            return [*block.body, node]

    if enabled:
        tree = ast.fix_missing_locations(Lower().visit(tree))
    exec(compile(tree, path, 'exec'), vars(module))
    return module, hits
