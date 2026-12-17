"""Offline final-state extraction for trusted, top-level integer loops."""
import ast
import builtins
from dataclasses import dataclass
from inspect import getsource

from matrix_scan import Decline, assign, dot, linear, name, named_call


def square(matrix):
    if len(matrix) == 2:
        # Off-diagonal terms share the trace. Both diagonals share b*c.
        (a, b), (c, d) = matrix
        trace, cross = a+d, b*c
        return ((a*a + cross, trace*b), (trace*c, d*d + cross))
    columns = tuple(zip(*matrix))
    return tuple(tuple(dot(r, c) for c in columns) for r in matrix)


@dataclass(frozen=True)
class Final:
    matrix: tuple
    start: tuple
    projection: tuple

    def power(self, n):
        if type(n) is not int:
            raise Decline
        state, matrix = self.start, self.matrix
        while n > 0:
            if n & 1:
                state = tuple(dot(r, state) for r in matrix)
            n >>= 1
            if n:
                matrix = square(matrix)
        return dot(self.projection, state)


def compile_final(fn):
    tree = ast.parse(getsource(fn)).body[0]
    if (not isinstance(tree, ast.FunctionDef) or tree.decorator_list
            or tree.args.vararg or tree.args.kwarg or tree.args.kwonlyargs
            or tree.args.posonlyargs or len(tree.args.args) != 1
            or len(tree.body) < 3 or fn.__closure__
            or fn.__globals__.get('range', fn.__builtins__.get('range')) is not builtins.range):
        raise Decline
    count = tree.args.args[0].arg
    loop, ret = tree.body[-2:]
    if (not isinstance(loop, ast.For) or loop.orelse or not isinstance(ret, ast.Return)
            or name(named_call(loop.iter, 'range')) != count):
        raise Decline
    reserved = {count, name(loop.target), 'range'}
    if len(reserved) != 3:
        raise Decline
    init = {}
    for stmt in tree.body[:-2]:
        assign(stmt, init, lambda v: (v,), reserved | set(init))
    size = len(init)
    if not size:
        raise Decline

    def unit(value):
        return (0,)*size + (value,)

    # The return is evaluated on the terminal state, including zero trips.
    basis = {key: tuple(int(i == j) for j in range(size+1))
             for i, key in enumerate(init)}
    output = linear(ret.value, basis, unit)
    env = basis.copy()
    for stmt in loop.body:
        assign(stmt, env, unit, reserved)
    rows = tuple(env[key] for key in init)
    start = tuple(v[0] for v in init.values())
    if any(row[-1] for row in rows + (output,)):
        return Final(rows + (unit(1),), start + (1,), output)
    return Final(tuple(row[:-1] for row in rows), start, output[:-1])
