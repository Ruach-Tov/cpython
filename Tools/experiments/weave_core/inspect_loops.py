"""Offline structural coverage audit on trusted fixture source, no dispatch hooks."""
import ast
from fractions import Fraction
from inspect import getsource
from math import lcm
from recurrence import Scan
from loop_cases import cases
from freeze_loops import reference


class Decline(Exception):
    pass


def name(node):
    if not isinstance(node, ast.Name):
        raise Decline
    return node.id


def named_call(node, target):
    if (not isinstance(node, ast.Call) or name(node.func) != target
            or len(node.args) != 1 or node.keywords):
        raise Decline
    return node.args[0]


def affine(node, values):
    if isinstance(node, ast.Name) and node.id in values:
        return values[node.id]
    if isinstance(node, ast.Constant) and type(node.value) is int:
        return 0, node.value
    if isinstance(node, ast.BinOp):
        a, b = affine(node.left, values)
        c, d = affine(node.right, values)
        if isinstance(node.op, ast.Add):
            return a+c, b+d
        if isinstance(node.op, ast.Sub):
            return a-c, b-d
        if isinstance(node.op, ast.Mult) and not (a and c):
            return a*d + b*c, b*d
    raise Decline


def assignment(stmt):
    if not isinstance(stmt, ast.Assign) or len(stmt.targets) != 1:
        raise Decline
    return name(stmt.targets[0]), stmt.value


def analyze(fn, args):
    tree = ast.parse(getsource(fn)).body[0]
    params = dict(zip((p.arg for p in tree.args.args), args, strict=True))
    if len(tree.body) != 3:
        raise Decline
    init, loop, result = tree.body
    history, empty = assignment(init)
    if (not isinstance(empty, ast.List) or empty.elts or history in params
            or not isinstance(result, ast.Return) or name(result.value) != history
            or not isinstance(loop, ast.For) or loop.orelse or len(loop.body) < 2):
        raise Decline
    index = name(loop.target)
    count = name(named_call(loop.iter, 'range'))
    if (index in params or index == history or type(params.get(count)) is not int
            or any(type(v) not in (int, Fraction) for v in params.values())):
        raise Decline
    update, emit = loop.body[-2:]
    state, rhs = assignment(update)
    if (state == count or type(params.get(state)) is not int
            or not isinstance(emit, ast.Expr) or not isinstance(emit.value, ast.Call)):
        raise Decline
    call = emit.value
    if (not isinstance(call.func, ast.Attribute) or name(call.func.value) != history
            or call.func.attr != 'append' or call.keywords or len(call.args) != 1
            or name(call.args[0]) != state):
        raise Decline
    values = {k: (0, v) for k, v in params.items()}
    values[state] = (1, 0)
    for stmt in loop.body[:-2]:
        key, expr = assignment(stmt)
        if key in values or key in (index, history):
            raise Decline
        values[key] = affine(expr, values)
    a, b = affine(named_call(rhs, 'round'), values)
    d = lcm(a.denominator, b.denominator)
    return Scan(int(a*d), int(b*d), d, 0), params[state], max(0, params[count])


if __name__ == '__main__':
    for split, fn, args in cases():
        try:
            scan, start, count = analyze(fn, args)
        except Decline:
            print(split, fn.__name__, 'declined')
            continue
        assert list(scan.states(start, count)) == reference(fn, args)
        print(split, fn.__name__, scan.coefficients, count)
