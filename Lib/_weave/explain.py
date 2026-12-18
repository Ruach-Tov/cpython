"""Opt-in diagnostics for permutation, pairwise, window and record reductions in the command-line script."""
import ast
from . import walk
from itertools import permutations
from math import factorial
import sys


_STANDARD = dict(len=len, range=range, max=max, sum=sum, factorial=factorial,
                 permutations=permutations)


def report(location, message):
    if sys.stderr is not None:
        print(f'[weave] {location}  {message}', file=sys.stderr)


def attempt(plan, names, location, explain):
    def run(matrix):
        # Resolve only the names actually used by the original function.
        # A user can replace any of them between calls.
        frame = sys._getframe(1)
        namespace, fallback = frame.f_globals, frame.f_builtins
        del frame
        for key in names:
            if namespace.get(key, fallback.get(key)) is not _STANDARD[key]:
                if explain:
                    report(location, f'original Python | changed or missing binding {key}')
                return None
        result = plan(matrix)
        if not explain:
            return result
        if plan.trace == ['original']:
            report(location, 'original Python | input guard or unsupported expression')
        elif plan.trace == ['direct']:
            report(location, f'direct enumeration | n={len(matrix)} below {plan.crossover}')
        else:
            n = len(matrix)
            count = f'{factorial(n):,}' if n <= 20 else f'{n}!'
            detail = ', '.join(plan.trace)
            if plan.trace == ['injective average, width 1']:
                detail = f'each single position has {n} equally likely images'
            report(location, f'reduced | n={n} | {detail} | '
                             f'skipped enumeration of {count} permutations')
        return result
    return run


def instrument(tree, filename, namespace, explain=True):
    """Insert a guarded early return. None resumes the original function body."""
    candidates = 0
    changed = False
    for fn in tree.body:
        if not isinstance(fn, ast.FunctionDef):
            continue
        names = {node.id for node in walk(fn) if isinstance(node, ast.Name)}
        location = f'{filename}:{fn.lineno} {fn.name}'
        # Quiet mode already installed lazy guards for the other families.
        if explain and 'permutations' in names:
            candidates += 1
            from .compiler import compile_tree
            plan = compile_tree(ast.Module(body=[fn], type_ignores=[]), lambda _: None)
            if plan.normalized is None:
                if explain:
                    report(location, 'original Python | unsupported permutation function')
                continue
            if 'Fraction' in names and 'Fraction' not in _STANDARD:
                from fractions import Fraction
                _STANDARD['Fraction'] = Fraction
            runner = attempt(plan, sorted(names & _STANDARD.keys()), location, explain)
            if explain:
                report(location, f'uniform permutation average | estimated width {plan.model.width}'
                                 f' | try reduction at n >= {plan.crossover}')
        elif explain and window_syntax(fn):
            candidates += 1
            from .windows import recognize
            runner = recognize(fn, location if explain else None)
            if runner is None:
                if explain:
                    report(location, 'original Python | unsupported window expression')
                continue
        elif explain and pair_syntax(fn):
            candidates += 1
            from .moments import recognize
            runner = recognize(fn, location if explain else None)
            if runner is None:
                if explain:
                    report(location, 'original Python | unsupported pairwise expression')
                continue
        else:
            from .records import recognize
            runner = recognize(fn, location if explain else None)
            if runner is None:
                continue
            candidates += 1

        # These names cannot collide with Python identifiers. Calling through
        # the module dictionary keeps the source signature and keyword binding.
        helper = f'_@weave:{fn.lineno}'
        temp = '_@weave:result'
        namespace[helper] = runner
        arity = len(fn.args.args) if window_syntax(fn) else 1
        args = [ast.Name(id=a.arg, ctx=ast.Load()) for a in fn.args.args[:arity]]
        call = ast.Call(func=ast.Name(id=helper, ctx=ast.Load()), args=args, keywords=[])
        save = ast.NamedExpr(target=ast.Name(id=temp, ctx=ast.Store()), value=call)
        test = ast.Compare(left=save, ops=[ast.IsNot()], comparators=[ast.Constant(None)])
        done = ast.Return(value=ast.Name(id=temp, ctx=ast.Load()))
        guard = ast.If(test=test, body=[done], orelse=[])
        ast.copy_location(guard, fn.body[0])
        fn.body.insert(0, ast.fix_missing_locations(guard))
        changed = True
    if explain and not candidates:
        report(filename, 'no top-level Weave candidates')
    return tree if changed else None


def specialize(source):
    """Finish recognition once, after the native demand threshold is met."""
    try:
        tree = ast.parse(source) if isinstance(source, str) else source
    except (SyntaxError, ValueError, RecursionError):
        return None
    if len(tree.body) != 1 or not isinstance(tree.body[0], ast.FunctionDef):
        return None
    if window_syntax(tree.body[0]):
        from .windows import recognize
        return recognize(tree.body[0])
    if pair_syntax(tree.body[0]):
        from .moments import recognize
        return recognize(tree.body[0])
    # Unlike eager recognition, imports now occur after user code. Decline
    # if a replaced module attribute would be mistaken for a standard binding.
    if (type(permutations) is not type or permutations.__module__ != 'itertools'
            or permutations.__name__ != 'permutations'
            or type(factorial) is not type(sys.getsizeof)
            or factorial.__module__ not in ('math', 'math.integer')
            or factorial.__name__ != 'factorial'):
        return None
    from .compiler import compile_tree
    plan = compile_tree(tree, lambda _: None)
    if plan.normalized is None:
        return None
    names = {node.id for node in walk(tree) if isinstance(node, ast.Name)}
    if 'Fraction' in names and 'Fraction' not in _STANDARD:
        from fractions import Fraction
        _STANDARD['Fraction'] = Fraction
    return attempt(plan, sorted(names & _STANDARD.keys()), None, False)


def pair_syntax(fn):
    match fn.body:
        case [ast.Return(value=ast.Call(func=ast.Name(id='sum'),
                                       args=[ast.GeneratorExp(generators=[_, _])]))]:
            return True
        case [ast.Assign(), ast.For(body=[ast.For()]), ast.Return()]:
            return True
    return False


def window_syntax(fn):
    if len(fn.args.args) not in (2, 3):
        return False
    match fn.body:
        case [ast.Return(ast.ListComp())] | [ast.Assign(), ast.For(), ast.Return()]:
            return True
    return False
