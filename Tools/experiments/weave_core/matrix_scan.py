"""Offline affine loop experiments on trusted, unchanged fixture source."""
import ast
from dataclasses import dataclass
from inspect import getsource
from operator import add, sub

from inspect_loops import Decline, InputScan, analyze, name, named_call


def combine(op, x, y):
    return tuple(map(op, x, y))


def linear(expr, env, unit):
    if isinstance(expr, ast.Name) and expr.id in env:
        return env[expr.id]
    if isinstance(expr, ast.Constant) and type(expr.value) is int:
        return unit(expr.value)
    if isinstance(expr, ast.UnaryOp) and isinstance(expr.op, ast.USub):
        return tuple(-v for v in linear(expr.operand, env, unit))
    if isinstance(expr, ast.BinOp):
        x = linear(expr.left, env, unit)
        y = linear(expr.right, env, unit)
        if isinstance(expr.op, (ast.Add, ast.Sub)):
            return combine(add if isinstance(expr.op, ast.Add) else sub, x, y)
        if isinstance(expr.op, ast.Mult):
            if any(x[:-1]):
                x, y = y, x
            if not any(x[:-1]):
                return tuple(x[-1] * v for v in y)
    raise Decline


def assign(stmt, env, unit, reserved):
    if isinstance(stmt, ast.AugAssign) and isinstance(stmt.op, (ast.Add, ast.Sub)):
        key = name(stmt.target)
        if key not in env or key in reserved:
            raise Decline
        op = add if isinstance(stmt.op, ast.Add) else sub
        env[key] = combine(op, env[key], linear(stmt.value, env, unit))
        return
    if not isinstance(stmt, ast.Assign):
        raise Decline
    # Evaluate all RHS forms in the old environment before updating any row.
    if isinstance(stmt.value, ast.Tuple) and len(stmt.targets) == 1:
        target = stmt.targets[0]
        if not isinstance(target, ast.Tuple) or len(target.elts) != len(stmt.value.elts):
            raise Decline
        keys = list(map(name, target.elts))
        rows = [linear(v, env, unit) for v in stmt.value.elts]
    else:
        keys = list(map(name, stmt.targets))
        rows = [linear(stmt.value, env, unit)] * len(keys)
    if reserved.intersection(keys) or len(set(keys)) != len(keys):
        raise Decline
    env.update(zip(keys, rows))


@dataclass(frozen=True)
class Plan:
    # Columns are old state, current input and constant. Last row emits output.
    rows: tuple
    initial: tuple
    stream: bool

    def inputs(self, data):
        if self.stream:
            if type(data) is not tuple or any(type(v) is not int for v in data):
                raise Decline
            return data
        if type(data) is not int:
            raise Decline
        return range(data)

    def bind(self):
        # Only compiler-generated identifiers and operators enter the source.
        names = [f'x{i}' for i in range(len(self.initial))]
        constants = {}

        def expression(row):
            terms = []
            for k, var in zip(row, names + ['sample', '1'], strict=True):
                if k:
                    key = f'k{len(constants)}'
                    constants[key] = k
                    terms.append(var if k == 1 else key if var == '1' else f'{key}*{var}')
            return ' + '.join(terms) or '0'

        # Reuse a state component when the output is already computed.
        if self.rows[-1] in self.rows[:-1]:
            output = names[self.rows.index(self.rows[-1])]
            lhs = ', '.join(names) + ','
            rhs = ', '.join(map(expression, self.rows[:-1])) + ','
        else:
            output = 'out'
            lhs = ', '.join(names + [output])
            rhs = ', '.join(map(expression, self.rows))
        if self.stream:
            header = ('    if type(data) is not tuple: raise Decline\n'
                      '    for sample in data:\n'
                      '        if type(sample) is not int: raise Decline\n')
        else:
            header = '    for sample in inputs(data):\n'
        code = ('def run(data):\n'
                '    history = []\n'
                f'    {", ".join(names)}, = initial\n'
                f'{header}'
                f'        {lhs} = {rhs}\n'
                f'        history.append({output})\n'
                '    return history\n')
        scope = dict(constants, initial=self.initial, inputs=self.inputs,
                     type=type, tuple=tuple, int=int, Decline=Decline, __builtins__={})
        exec(code, scope)
        return scope['run']

    def prefixes(self, data):
        # Serial simulation of a parallel tree scan. Use homogeneous coordinates.
        leaves = [tuple(r[:-2] + (r[-1] + r[-2]*u,) for r in self.rows[:-1])
                  + ((0,)*len(self.initial) + (1,),) for u in self.inputs(data)]
        if not leaves:
            return []
        states = exclusive(leaves, self.initial + (1,))
        out = self.rows[-1]
        return [dot(out[:-2], s[:-1]) + out[-2]*u + out[-1]
                for s, u in zip(states, data if self.stream else range(data), strict=True)]


def dot(x, y):
    return sum(a*b for a, b in zip(x, y, strict=True))


def exclusive(maps, start):
    if len(maps) == 1:
        return [start]
    pairs = [tuple(tuple(dot(row, col) for col in zip(*first)) for row in second)
             for first, second in zip(maps[::2], maps[1::2])]
    if len(maps) % 2:
        pairs.append(maps[-1])
    result = []
    for j, state in enumerate(exclusive(pairs, start)):
        result.append(state)
        if 2*j+1 < len(maps):
            result.append(tuple(dot(r, state) for r in maps[2*j]))
    return result


def coupled(fn, args):
    tree = ast.parse(getsource(fn)).body[0]
    if (not isinstance(tree, ast.FunctionDef) or tree.decorator_list
            or tree.args.vararg or tree.args.kwarg or tree.args.kwonlyargs
            or tree.args.posonlyargs or len(tree.args.args) != len(args)
            or len(tree.body) < 4):
        raise Decline
    params = dict(zip((p.arg for p in tree.args.args), args))
    loop, ret = tree.body[-2:]
    if (not isinstance(loop, ast.For) or loop.orelse or not loop.body
            or not isinstance(ret, ast.Return)):
        raise Decline
    history, index = name(ret.value), name(loop.target)
    stream = isinstance(loop.iter, ast.Name)
    driver = name(loop.iter if stream else named_call(loop.iter, 'range'))
    if (driver not in params or history in params or index in params or history == index
            or any(isinstance(n, ast.Name) and n.id == 'range'
                   and isinstance(n.ctx, ast.Store) for n in ast.walk(tree))
            or 'range' in params):
        raise Decline
    data = params.pop(driver)
    if any(type(v) is not int for v in params.values()):
        raise Decline
    init = {}
    found = False
    reserved = set(params) | {driver, history, index}
    for stmt in tree.body[:-2]:
        if (isinstance(stmt, ast.Assign) and isinstance(stmt.value, ast.List)
                and not stmt.value.elts and len(stmt.targets) == 1
                and name(stmt.targets[0]) == history and not found):
            found = True
        else:
            assign(stmt, init, lambda v: (v,), reserved | set(init))
    if not found or not init:
        raise Decline
    n = len(init)

    def unit(v):
        return (0,)*(n+1) + (v,)

    env = {k: unit(v) for k, v in params.items()}
    for i, key in enumerate([*init, index] if stream else init):
        env[key] = tuple(int(i == j) for j in range(n+2))
    for stmt in loop.body[:-1]:
        assign(stmt, env, unit, reserved)
    emit = loop.body[-1]
    if not isinstance(emit, ast.Expr) or not isinstance(emit.value, ast.Call):
        raise Decline
    call = emit.value
    if (not isinstance(call.func, ast.Attribute) or call.func.attr != 'append'
            or name(call.func.value) != history or call.keywords or len(call.args) != 1):
        raise Decline
    rows = tuple(env[k] for k in init) + (linear(call.args[0], env, unit),)
    plan = Plan(rows, tuple(v[0] for v in init.values()), stream)
    plan.inputs(data)
    return plan, data


def lift(scan, start):
    """Prove nearest-even rounding is a constant offset for every integer state."""
    stream = isinstance(scan, InputScan)
    if stream:
        a, u, b, d = scan.coefficients
    else:
        a, b, d = scan.coefficients
        u = 0
    if a % d or u % d:
        raise Decline
    a, u = a//d, u//d
    q, r = divmod(b, d)
    if 2*r == d and (a % 2 or u % 2):
        raise Decline
    row = (a, u, q + (2*r > d or (2*r == d and q % 2)))
    return Plan((row, row), (start,), stream)


def recognize(fn, args):
    try:
        plan, data = coupled(fn, args)
    except Decline:
        if {'round', 'range'}.intersection(fn.__code__.co_varnames):
            raise Decline
        scan, start, data = analyze(fn, args)
        try:
            plan = lift(scan, start)
        except Decline:
            return lambda values: list(scan.states(start, values)), data, None
    return plan.bind(), data, plan
