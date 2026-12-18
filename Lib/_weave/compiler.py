"""Explicit compiler for trusted standalone Python source with standard bindings."""
import ast
from dataclasses import dataclass
from fractions import Fraction
from itertools import permutations
from math import factorial, perm

from .cost import analyze
from .recognize import Declined, normalize as normalize_source


class Unsupported(Exception):
    pass


@dataclass(frozen=True)
class Slot:
    index: int


@dataclass(frozen=True)
class Expr:
    op: str
    args: tuple

    def __add__(self, other):
        return Expr('+', (self, other))

    __radd__ = __add__

    def __mul__(self, other):
        return Expr('*', (self, other))

    __rmul__ = __mul__

    def __pow__(self, exponent):
        if type(exponent) is not int or exponent != 2:
            raise Unsupported
        return self * self


@dataclass(frozen=True)
class Row:
    n: int
    row: object

    def __getitem__(self, column):
        for index in (self.row, column):
            if type(index) is not Slot and not (
                    type(index) is int and 0 <= index < self.n):
                raise Unsupported
        return Expr('read', (self.row, column))


class Matrix:
    def __init__(self, n):
        self.n = n

    def __len__(self):
        return self.n

    def __getitem__(self, row):
        return Row(self.n, row)


def maximum(x, y):
    return Expr('max', (x, y))


def flatten(expr):
    """Iterative to accommodate long left-associated sums."""
    stack = [expr]
    while stack:
        x = stack.pop()
        if isinstance(x, Expr) and x.op == '+':
            stack.extend(reversed(x.args))
        elif type(x) is not int or x:
            yield x


def slots(x):
    if isinstance(x, Slot):
        return {x.index}
    if isinstance(x, Expr):
        return set().union(*(slots(v) for v in x.args))
    if type(x) is int:
        return set()
    raise Unsupported


def value(x, a, images):
    if type(x) is int:
        return x
    if isinstance(x, Slot):
        return images[x.index]
    left, right = (value(v, a, images) for v in x.args)
    if x.op == 'read':
        return a[left][right]
    if x.op == 'max':
        return max(left, right)
    if x.op == '+':
        return left + right
    if x.op == '*':
        return left * right
    raise Unsupported


def linear(expr, a):
    """Group additive terms by the sole domain position they observe."""
    rows = {}
    constant = 0
    for term in flatten(expr):
        support = slots(term)
        if len(support) > 1:
            return None
        if not support:
            constant += value(term, a, {})
            continue
        i, = support
        if i not in rows:
            rows[i] = [0] * len(a)
        for j in range(len(a)):
            rows[i][j] += value(term, a, {i: j})
    return constant, rows


def contract(left, right, n):
    """Split the product by whether the two domain positions coincide."""
    c, x = left
    d, y = right
    sx = {i: sum(row) for i, row in x.items()}
    sy = {i: sum(row) for i, row in y.items()}
    tx, ty = sum(sx.values()), sum(sy.values())
    common = x.keys() & y.keys()
    diagonal = sum(sumprod(x[i], y[i]) for i in common)
    ans = c*d + Fraction(c*ty + d*tx + diagonal, n)
    if n > 1:
        cx = [sum(col) for col in zip(*x.values())]
        cy = [sum(col) for col in zip(*y.values())]
        distinct = tx*ty - sum(sx[i]*sy[i] for i in common)
        distinct -= sumprod(cx, cy) - diagonal
        ans += Fraction(distinct, n*(n-1))
    return ans


def sumprod(a, b):
    return sum(x*y for x, y in zip(a, b))


def canonical(x, labels):
    """Rename positions in order of appearance. Uniform permutations ignore names."""
    if type(x) is int:
        return x
    if isinstance(x, Slot):
        return Slot(labels.setdefault(x.index, len(labels)))
    if isinstance(x, Expr):
        return Expr(x.op, tuple(canonical(v, labels) for v in x.args))
    raise Unsupported


def expectation(expr, a, log):
    n = len(a)
    if isinstance(expr, Expr) and expr.op == '*':
        x, y = expr.args
        left = linear(x, a)
        right = left if x is y else linear(y, a)
        if left is not None and right is not None:
            log.append('coincident/distinct contraction')
            return contract(left, right, n)
    total = Fraction()
    width = 0
    cache = {}
    for term in flatten(expr):
        labels = {}
        term = canonical(term, labels)
        if term in cache:
            total += cache[term]
            continue
        k = len(labels)
        if k > 3:
            raise Unsupported
        width = max(width, k)
        subtotal = sum(value(term, a, js)
                       for js in permutations(range(n), k))
        cache[term] = Fraction(subtotal, perm(n, k))
        total += cache[term]
    log.append(f'injective average, width {width}')
    return total


def require(ok):
    if not ok:
        raise Unsupported


def call(node, name):
    return isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == name


def translate(source, automatic):
    """Accept n=len(a), zero accumulators, one uniform loop and normalized outputs."""
    tree = ast.parse(source)
    require(len(tree.body) == 1 and isinstance(tree.body[0], ast.FunctionDef))
    fn = tree.body[0]
    require(not fn.decorator_list and ast.unparse(fn.args) == 'a')
    require(len(fn.body) >= 4 and ast.unparse(fn.body[0]) == 'n = len(a)')
    loop, ret = fn.body[-2:]
    require(isinstance(loop, ast.For) and not loop.orelse
            and ast.unparse(loop.target) == 'p'
            and ast.unparse(loop.iter) == 'permutations(range(n))'
            and isinstance(ret, ast.Return))
    accum = set()
    for init in fn.body[1:-2]:
        require(isinstance(init, ast.Assign) and ast.unparse(init.value) == '0')
        for t in init.targets:
            require(isinstance(t, ast.Name))
            accum.add(t.id)
    reserved = {'a', 'n', 'p', 'sum', 'range', 'len', 'max', 'Fraction',
                'permutations', 'factorial', '_reduce', '_sample'}
    require(not accum & reserved)
    require(fn.name not in reserved)
    assigned = set()
    updated = set()
    for stmt in loop.body:
        if isinstance(stmt, ast.Assign):
            require(len(stmt.targets) == 1 and isinstance(stmt.targets[0], ast.Name))
            name = stmt.targets[0].id
            require(name not in reserved | accum | assigned)
        else:
            require(isinstance(stmt, ast.AugAssign) and isinstance(stmt.op, ast.Add)
                    and isinstance(stmt.target, ast.Name) and stmt.target.id in accum)
            updated.add(stmt.target.id)
        locals_ = set()
        for node in ast.walk(stmt.value):
            require(isinstance(node, (ast.Name, ast.Load, ast.Store, ast.Constant,
                    ast.Subscript, ast.BinOp, ast.Add, ast.Mult, ast.Pow, ast.Mod,
                    ast.FloorDiv, ast.Call, ast.GeneratorExp, ast.comprehension)))
            if isinstance(node, ast.comprehension):
                require(not node.ifs and not node.is_async and call(node.iter, 'range')
                        and isinstance(node.target, ast.Name)
                        and node.target.id not in reserved | accum | assigned)
                locals_.add(node.target.id)
            if isinstance(node, ast.Constant):
                require(type(node.value) is int)
            if isinstance(node, ast.Call):
                require(any(call(node, k) for k in ('range', 'sum', 'max')))
                if call(node, 'max'):
                    require(len(node.args) == 2)
            if isinstance(node, ast.Name):
                require(node.id not in accum)
            if isinstance(node, ast.Subscript) and isinstance(node.value, ast.Name):
                require(node.value.id in ('a', 'p'))
        for node in ast.walk(stmt.value):
            if isinstance(node, ast.Name):
                require(node.id in assigned | locals_ | {'a','n','p','range','sum','max'})
        if isinstance(stmt, ast.Assign):
            assigned.add(name)
        else:
            stmt.value = ast.Call(ast.Name('_reduce', ast.Load()), [stmt.value], [])
    require(updated == accum)

    def normalize(node):
        if call(node, 'Fraction'):
            require(len(node.args) == 2 and not node.keywords
                    and isinstance(node.args[0], ast.Name) and node.args[0].id in accum
                    and ast.unparse(node.args[1]) == 'factorial(n)')
            return ast.Call(ast.Name('Fraction', ast.Load()), [node.args[0]], [])
        if isinstance(node, ast.Constant) and type(node.value) is int:
            return node
        require(isinstance(node, ast.BinOp) and isinstance(node.op, (
            ast.Add, ast.Sub, ast.Mult, ast.Pow)))
        node.left, node.right = normalize(node.left), normalize(node.right)
        return node

    model = analyze(loop) if automatic else None
    ret.value = normalize(ret.value)
    loop.iter = ast.Name('_sample', ast.Load())
    return compile(ast.fix_missing_locations(tree), '<support>', 'exec'), fn.name, model


def compile_source(source, *, automatic=True):
    """Trusted source only. Calls expose the chosen path through run.trace."""
    env = dict(permutations=permutations, factorial=factorial, Fraction=Fraction)
    exec(source, env)
    tree = ast.parse(source)
    original = env[tree.body[0].name]
    return compile_tree(tree, original, automatic=automatic)


def compile_tree(tree, original, *, automatic=True):
    """Compile an existing AST without executing the source or its definitions."""
    normalized = None
    divide = False
    try:
        normalized, divide = normalize_source(tree)
        code, name, model = translate(normalized, automatic)
    except (Unsupported, Declined):
        code = model = normalized = None
    crossover = model.crossover() if model else 0

    def run(a):
        builtin = type(a) is list or type(a) is tuple
        if crossover and builtin and len(a) < crossover:
            run.trace = ['direct']
            return original(a)
        run.trace = []
        if (code and builtin and a
                and all((type(row) is tuple or type(row) is list) and len(row) == len(a)
                        and all(type(x) is int for x in row) for row in a)):
            sample = tuple(map(Slot, range(len(a))))
            scope = dict(_sample=(sample,), Fraction=Fraction, max=maximum,
                         _reduce=lambda x: expectation(x, a, run.trace))
            try:
                exec(code, scope)
                result = scope[name](Matrix(len(a)))
                if divide:
                    # The source divides two integers once, after accumulation.
                    return result.numerator / result.denominator
                return result
            except (Unsupported, TypeError, IndexError, RecursionError):
                pass
        run.trace = ['original']
        return original(a)
    run.output_division = bool(code and divide)
    run.normalized = normalized
    run.model = model
    run.crossover = crossover
    return run
