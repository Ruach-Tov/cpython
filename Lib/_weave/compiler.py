"""Explicit compiler for trusted standalone Python source with standard bindings."""
import ast
from . import walk
from itertools import permutations
from math import factorial

from .cost import analyze
from .recognize import Declined, normalize as normalize_source


class Unsupported(Exception):
    pass


def require(ok):
    if not ok:
        raise Unsupported


def call(node, name):
    return isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == name


def unary(node, operation, argument):
    return (call(node, operation) and not node.keywords and len(node.args) == 1
            and isinstance(node.args[0], ast.Name) and node.args[0].id == argument)


def is_assignment_sum(term):
    if not (call(term, 'sum') and len(term.args) == 1):
        return False
    gen = term.args[0]
    if not isinstance(gen, ast.GeneratorExp) or len(gen.generators) != 1:
        return False
    clause = gen.generators[0]
    if not unary(clause.iter, 'range', 'n'):
        return False
    match gen.elt:
        case ast.Subscript(value=ast.Subscript(value=ast.Name(id='a'),
                                               slice=ast.Name(id=row)),
                           slice=ast.Subscript(value=ast.Name(id='p'),
                                               slice=ast.Name(id=position))):
            return row == position == clause.target.id
    return False


def translate(source, automatic):
    """Accept n=len(a), zero accumulators, one uniform loop and normalized outputs."""
    tree = ast.parse(source)
    require(len(tree.body) == 1 and isinstance(tree.body[0], ast.FunctionDef))
    fn = tree.body[0]
    # The normalizer generates this fixed signature and loop header.
    match fn.args:
        case ast.arguments(posonlyargs=[], args=[ast.arg(arg='a', annotation=None)],
                           vararg=None, kwonlyargs=[], kwarg=None, defaults=[]):
            pass
        case _:
            raise Unsupported
    require(not fn.decorator_list and len(fn.body) >= 4)
    match fn.body[0]:
        case ast.Assign(targets=[ast.Name(id='n')], value=value):
            require(unary(value, 'len', 'a'))
        case _:
            raise Unsupported
    loop, ret = fn.body[-2:]
    require(isinstance(loop, ast.For) and not loop.orelse
            and isinstance(loop.target, ast.Name) and loop.target.id == 'p'
            and call(loop.iter, 'permutations') and not loop.iter.keywords
            and len(loop.iter.args) == 1 and unary(loop.iter.args[0], 'range', 'n')
            and isinstance(ret, ast.Return))
    accum = set()
    for init in fn.body[1:-2]:
        require(isinstance(init, ast.Assign) and isinstance(init.value, ast.Constant)
                and type(init.value.value) is int and init.value.value == 0)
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
        for node in walk(stmt.value):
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
        for node in walk(stmt.value):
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
                    and unary(node.args[1], 'factorial', 'n'))
            return ast.Call(ast.Name('Fraction', ast.Load()), [node.args[0]], [])
        if isinstance(node, ast.Constant) and type(node.value) is int:
            return node
        require(isinstance(node, ast.BinOp) and isinstance(node.op, (
            ast.Add, ast.Sub, ast.Mult, ast.Pow)))
        node.left, node.right = normalize(node.left), normalize(node.right)
        return node

    # For each row i, p[i] visits each column (n-1)! times. Summing
    # all entries and dividing once by n gives the same integer ratio.
    row_mean = False
    if (len(loop.body) == 1 and isinstance(ret.value, ast.Call)
            and len(ret.value.args) == 2 and len(accum) == 1):
        match loop.body[0]:
            case ast.AugAssign(value=ast.Call(args=[term])):
                row_mean = is_assignment_sum(term)
    model = analyze(loop) if automatic else None
    ret.value = normalize(ret.value)
    loop.iter = ast.Name('_sample', ast.Load())
    return compile(ast.fix_missing_locations(tree), '<support>', 'exec'), fn.name, model, row_mean


def compile_source(source, *, automatic=True):
    """Trusted source only. Calls expose the chosen path through run.trace."""
    from fractions import Fraction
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
        code, name, model, row_mean = translate(normalized, automatic)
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
            if divide and row_mean:
                run.trace = ['injective average, width 1']
                return sum(map(sum, a)) / len(a)
            from .runtime import Fraction, Matrix, Slot, expectation, maximum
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
