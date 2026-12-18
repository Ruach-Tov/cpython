"""Reduce bounded bivariate integer polynomials over a square or strict lower triangle."""
import ast
import sys


class Declined(Exception):
    pass


def require(test):
    if not test:
        raise Declined


def name(node):
    require(isinstance(node, ast.Name))
    return node.id


def argument(call, expected):
    require(isinstance(call, ast.Call) and name(call.func) == expected
            and len(call.args) == 1 and not call.keywords)
    return call.args[0]


def extract(fn):
    args = fn.args
    require(not (fn.decorator_list or fn.returns or getattr(fn, 'type_params', ())
                 or args.posonlyargs or args.kwonlyargs or args.defaults
                 or args.vararg or args.kwarg))
    require(len(args.args) == 1 and not args.args[0].annotation)
    domain = args.args[0].arg
    if len(fn.body) == 1:
        ret = fn.body[0]
        require(isinstance(ret, ast.Return))
        call = ret.value
        require(isinstance(call, ast.Call) and name(call.func) == 'sum'
                and len(call.args) == 1 and not call.keywords)
        gen = call.args[0]
        require(isinstance(gen, ast.GeneratorExp) and len(gen.generators) == 2)
        outer, inner = gen.generators
        require(not any(g.ifs or g.is_async for g in gen.generators))
        expr = gen.elt
        reserved = 'sum'
    else:
        require(len(fn.body) == 3)
        init, outer, ret = fn.body
        require(isinstance(init, ast.Assign) and len(init.targets) == 1
                and isinstance(init.value, ast.Constant)
                and type(init.value.value) is int and init.value.value == 0)
        reserved = name(init.targets[0])
        require(isinstance(ret, ast.Return) and name(ret.value) == reserved)
        require(isinstance(outer, ast.For) and not outer.orelse and len(outer.body) == 1)
        inner = outer.body[0]
        require(isinstance(inner, ast.For) and not inner.orelse and len(inner.body) == 1)
        update = inner.body[0]
        require(isinstance(update, ast.AugAssign) and isinstance(update.op, ast.Add)
                and name(update.target) == reserved)
        expr = update.value
    x, y = name(outer.target), name(inner.target)
    require(len({x, y, domain, reserved}) == 4)
    if isinstance(outer.iter, ast.Name):
        require(name(outer.iter) == name(inner.iter) == domain)
        return expr, x, y
    require({x, y, domain, reserved}.isdisjoint({'range', 'len'}))
    require(name(argument(argument(outer.iter, 'range'), 'len')) == domain)
    require(name(argument(inner.iter, 'range')) == x)
    return expr, (domain, x), (domain, y)


def add_term(poly, key, value):
    value += poly.get(key, 0)
    require(value.bit_length() <= 128)
    if value:
        poly[key] = value
    else:
        poly.pop(key, None)


def multiply(left, right):
    product = {}
    for (i, j), a in left.items():
        for (k, l), b in right.items():
            require(i+j+k+l <= 6)
            add_term(product, (i+k, j+l), a*b)
    return product


def expand(expr, x, y):
    if isinstance(expr, ast.Subscript):
        key = name(expr.value), name(expr.slice)
        require(key in (x, y))
        return {(1, 0) if key == x else (0, 1): 1}
    if isinstance(expr, ast.Name):
        require(expr.id in (x, y))
        return {(1, 0) if expr.id == x else (0, 1): 1}
    if isinstance(expr, ast.Constant):
        require(type(expr.value) is int and expr.value.bit_length() <= 64)
        return {(0, 0): expr.value}
    if isinstance(expr, ast.UnaryOp) and isinstance(expr.op, ast.USub):
        return {key: -v for key, v in expand(expr.operand, x, y).items()}
    require(isinstance(expr, ast.BinOp))
    left = expand(expr.left, x, y)
    if isinstance(expr.op, ast.Pow):
        require(isinstance(expr.right, ast.Constant) and type(expr.right.value) is int
                and 0 <= expr.right.value <= 6)
        product = {(0, 0): 1}
        for _ in range(expr.right.value):
            product = multiply(product, left)
        return product
    right = expand(expr.right, x, y)
    if isinstance(expr.op, ast.Mult):
        return multiply(left, right)
    require(isinstance(expr.op, (ast.Add, ast.Sub)))
    for key, value in right.items():
        add_term(left, key, value if isinstance(expr.op, ast.Add) else -value)
    return left


def formula(terms):
    parts = []
    for (i, j), c in terms.items():
        product = f'M{i} * M{j}' if i != j else f'M{i}**2'
        factor = '' if abs(c) == 1 else f'{abs(c)} * '
        parts.append(('- ' if c < 0 else '+ ') + factor + product)
    return ' '.join(parts).removeprefix('+ ') or '0'


def prefix_plan(poly):
    """Evaluate x**a times the sum of earlier y**b, then extend each sum."""
    terms = [(a, b, c) for (a, b), c in sorted(poly.items()) if c]
    indices = sorted({b for _, b, _ in terms})
    high = sorted({k for a, b, _ in terms for k in (a, b) if k > 1})

    def evaluate(values):
        earlier = [0] * 7
        powers = [1] * 7
        total = 0
        for value in values:
            powers[1] = value
            for k in high:
                powers[k] = value**k
            for a, b, c in terms:
                total += c * powers[a] * earlier[b]
            for b in indices:
                earlier[b] += powers[b]
        return total

    return evaluate, indices


def recognize(fn, location=None):
    try:
        expr, x, y = extract(fn)
        from . import walk
        for count, _ in enumerate(walk(expr), 1):
            require(count <= 96)
        poly = expand(expr, x, y)
    except Declined:
        return None

    triangle = isinstance(x, tuple)
    prefix = None
    diagonal = {}
    terms = {}
    if triangle and any(poly.get((j, i), 0) != c for (i, j), c in poly.items()):
        prefix, indices = prefix_plan(poly)
    else:
        # Twice the strict triangle plus the diagonal is the whole square
        # exactly when the expanded polynomial is symmetric.
        for (i, j), c in poly.items():
            key = (min(i, j), max(i, j))
            terms[key] = terms.get(key, 0) + c
            if triangle:
                diagonal[i+j] = diagonal.get(i+j, 0) + c
        diagonal = {k: c for k, c in diagonal.items() if c}
        terms = {k: c for k, c in sorted(terms.items()) if c}
        powers = sorted(({k for pair in terms for k in pair} | diagonal.keys()) - {0})

    bindings = ['sum'] if len(fn.body) == 1 else []
    if triangle:
        bindings.extend(('range', 'len'))

    if location:
        from .explain import report
        domain = f'{y[1]} < {x[1]}' if triangle else 'all ordered pairs'
        report(location, f'{ast.unparse(expr)} over {domain}')
        if prefix:
            row = ' + '.join(f'({c}) * x**{a} * P{b}'
                             for (a, b), c in sorted(poly.items()) if c)
            report(location, 'order matters | x is the current value. Pk sums kth '
                   'powers of earlier values. Add this row before updating P.')
            report(location, row)
        elif triangle:
            correction = ' + '.join(f'({c}) * M{k}' for k, c in diagonal.items()) or '0'
            report(location, 'symmetric | Mk sums kth powers, M0 = n. '
                   'Remove the diagonal and halve the square.')
            report(location, f'({formula(terms)} - ({correction})) // 2')
        else:
            report(location, 'Mk = sum of kth powers, M0 = n. Each x**i * y**j '
                   'contributes Mi * Mj because the two loops are independent.')
            report(location, f'combine symmetric terms -> {formula(terms)}')

    def run(values):
        if bindings:
            frame = sys._getframe(1)
            namespace, builtins = frame.f_globals, frame.f_builtins
            del frame
            for key in bindings:
                actual = namespace.get(key, builtins.get(key))
                expected = sum if key == 'sum' else range if key == 'range' else len
                kind = type if key == 'range' else type(sys.getsizeof)
                if (actual is not expected or type(actual) is not kind
                        or actual.__module__ != 'builtins' or actual.__name__ != key):
                    if location:
                        report(location, f'original Python | changed {key} binding')
                    return None
        if (type(values) is not list and type(values) is not tuple) or len(values) < 32:
            if location:
                report(location, 'original Python | small input or nonstandard container')
            return None
        # Even a completely cancelled polynomial must pass the element guard.
        for value in values:
            if type(value) is not int:
                if location:
                    report(location, 'original Python | exact integers required')
                return None
        if prefix:
            if location:
                n = len(values)
                report(location, f'reduced | {n*(n-1)//2:,} pairs replaced by '
                       f'running prefix sums of powers {indices}')
            return prefix(values)
        moments = {0: len(values)}
        for k in powers:
            total = 0
            if k == 1:
                for value in values:
                    total += value
            else:
                for value in values:
                    total += value**k
            moments[k] = total
        answer = 0
        for (i, j), c in terms.items():
            answer += c * moments[i] * moments[j]
        if triangle:
            for k, c in diagonal.items():
                answer -= c * moments[k]
            answer //= 2
        if location:
            n = len(values)
            pairs = n*(n-1)//2 if triangle else n*n
            report(location, f'reduced | {pairs:,} pairs replaced by '
                             f'{len(powers)} power sums and one integer check per item')
        return answer
    return run
