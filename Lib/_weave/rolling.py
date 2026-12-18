"""Derive the moments demanded by complete, aligned integer windows."""
import ast
import sys

from . import walk
from .moments import Declined, expand, name, require
from .windows import bounds


_BINARY = {ast.Add: '+', ast.Sub: '-', ast.Mult: '*',
           ast.Div: '/', ast.FloorDiv: '//', ast.Pow: '**'}


def monomial(a, b, index):
    factors = []
    for signal, power in (('x', a), ('y', b)):
        if power:
            base = f'{signal}[{index}]'
            factors.append(base if power == 1 else f'{base}**{power}')
    return ' * '.join(factors)


def kernel(keys, expression):
    """Emit only fixed syntax, internal slot numbers and bounded integers.

    Never interpolate input text, identifiers or AST dumps. The output
    expression comes exclusively from the restricted arithmetic grammar.
    """
    lines = ['def scan(x, y, w, end):', '    m0 = w']
    for k in range(1, len(keys)+1):
        lines.append(f'    m{k} = 0')
    lines.append('    for i in range(w):')
    for k, (a, b) in enumerate(keys, 1):
        lines.append(f'        m{k} += {monomial(a, b, "i")}')
    lines.extend([f'    result = [{expression}]',
                  '    for i in range(w, end):', '        j = i - w'])
    for k, (a, b) in enumerate(keys, 1):
        new = monomial(a, b, 'i')
        old = monomial(a, b, 'j')
        lines.append(f'        m{k} += {new} - {old}')
    lines.extend([f'        result.append({expression})', '    return result'])
    scope = {'__builtins__': {}, 'range': range}
    code = compile('\n'.join(lines), '<weave rolling moments>', 'exec',
                   dont_inherit=True)
    exec(code, scope)
    return scope['scan']


def plan(item, signals, width, index, domain, location):
    # Each (a,b) denotes sum(x**a * y**b) on this window. Slot zero is w.
    slots = {(0, 0): 0}
    endings = set()
    bindings = {'sum': sum, 'len': len, 'range': range}

    def source(node):
        require(isinstance(node, ast.Subscript) and isinstance(node.slice, ast.Slice)
                and node.slice.step is None and name(node.value) in signals)
        last = bounds(domain, node.slice.lower, node.slice.upper, signals[0],
                      width, index)
        require(last is not None)
        endings.add(last)
        return signals.index(name(node.value))

    def polynomial(node):
        if isinstance(node, ast.Subscript):
            return {(1, 0) if source(node) == 0 else (0, 1): 1}
        require(isinstance(node, ast.GeneratorExp) and len(node.generators) == 1)
        gen = node.generators[0]
        require(not gen.ifs and not gen.is_async)
        variables = [None, None]
        if isinstance(gen.target, ast.Name):
            variables[source(gen.iter)] = name(gen.target)
        else:
            require(isinstance(gen.target, ast.Tuple) and len(gen.target.elts) == 2)
            call = gen.iter
            require(isinstance(call, ast.Call) and name(call.func) == 'zip'
                    and not call.keywords and len(call.args) == 2)
            bindings['zip'] = zip
            for target, seq in zip(gen.target.elts, call.args):
                pos = source(seq)
                require(variables[pos] is None)
                variables[pos] = name(target)
            require(variables[0] != variables[1])
        return expand(node.elt, *variables)

    def lower(node, depth=0):
        # Only expand inside sum. Preserve the source tree outside it,
        # especially the placement of divisions and floating operations.
        require(depth <= 6)
        if isinstance(node, ast.Name):
            require(node.id == width)
            return 'm0'
        if isinstance(node, ast.Constant):
            value = node.value
            require(type(value) is int and value.bit_length() <= 64)
            return str(value)
        if isinstance(node, ast.BinOp):
            op = _BINARY.get(type(node.op))
            require(op is not None)
            if isinstance(node.op, ast.Pow):
                require(isinstance(node.right, ast.Constant)
                        and type(node.right.value) is int and 0 <= node.right.value <= 6)
            left = lower(node.left, depth+1)
            right = lower(node.right, depth+1)
            return f'({left} {op} {right})'
        require(isinstance(node, ast.Call) and name(node.func) == 'sum'
                and not node.keywords and len(node.args) == 1)
        terms = [(slots.setdefault(key, len(slots)), c)
                 for key, c in polynomial(node.args[0]).items() if c]
        parts = [f'm{k}' if c == 1 else f'({c} * m{k})' for k, c in terms]
        return '(' + ' + '.join(parts) + ')' if parts else '0'

    try:
        for count, _ in enumerate(walk(item), 1):
            require(count <= 192)
        output = lower(item)
        require(len(endings) == 1 and len(slots) > 1)
    except Declined:
        return None
    include_last = endings.pop()
    keys = tuple(slots)[1:]
    scan = kernel(keys, output)
    if location:
        from .explain import report
        report(location, 'running moments | m0 = width, ' + ', '.join(
            f'm{k} = sum({monomial(a, b, "i")})'
            for k, (a, b) in enumerate(keys, 1)))
        report(location, f'per window -> {output}')
        report(location, 'remove the outgoing terms, add the incoming terms, '
               'then evaluate the original arithmetic for each output')

    def run(*args):
        if len(args) != len(signals)+1:
            return None
        frame = sys._getframe(1)
        namespace, fallback = frame.f_globals, frame.f_builtins
        del frame
        for key, expected in bindings.items():
            kind = type if key in ('zip', 'range') else type(sys.getsizeof)
            if (namespace.get(key, fallback.get(key)) is not expected
                    or type(expected) is not kind or expected.__module__ != 'builtins'
                    or expected.__name__ != key):
                if location:
                    report(location, f'original Python | changed {key} binding')
                return None
        xs, w = args[0], args[-1]
        if (type(w) is not int or w < 16 or
                any(type(v) is not list and type(v) is not tuple for v in args[:-1])
                or w > len(xs)-32 or any(len(v) != len(xs) for v in args[1:-1])):
            if location:
                report(location, 'original Python | need aligned sequences and overlap')
            return None
        for values in args[:-1]:
            for x in values:
                if type(x) is not int:
                    if location:
                        report(location, 'original Python | exact integer samples required')
                    return None
        ys = args[1] if len(signals) == 2 else None
        end = len(xs) if include_last else len(xs)-1
        try:
            result = scan(xs, ys, w, end)
        except ArithmeticError:
            return None
        if location:
            report(location, f'reduced | {len(result):,} windows, {len(keys)} rolling sums')
        return result
    return run
