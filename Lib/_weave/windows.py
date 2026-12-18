"""Strictly advancing, complete windows over a stable integer sequence."""
import ast
import sys


def recognize(fn, location=None):
    args = fn.args
    if (fn.decorator_list or fn.returns or getattr(fn, 'type_params', ())
            or args.posonlyargs or args.kwonlyargs or args.defaults or args.vararg
            or args.kwarg or len(args.args) not in (2, 3) or any(a.annotation for a in args.args)):
        return None
    *signals, width = [a.arg for a in args.args]
    xs = signals[0]
    names = [*signals, width, 'sum', 'range', 'len']
    match fn.body:
        case [ast.Return(ast.ListComp(item, [ast.comprehension(
                ast.Name(index), domain, [], 0)]))]:
            pass
        case [ast.Assign([ast.Name(out)], ast.List([])),
              ast.For(ast.Name(index), domain, [ast.Expr(ast.Call(
                  ast.Attribute(ast.Name(target), 'append'), [item], []))], []),
              ast.Return(ast.Name(result))] if out == target == result:
            names.append(out)
        case _:
            return None
    names.append(index)
    if len(set(names)) != len(names):
        return None

    # Keep the compact sum-only plan independent of the polynomial compiler.
    simple = item
    divide = None
    if (isinstance(item, ast.BinOp) and isinstance(item.op, (ast.Div, ast.FloorDiv))
            and isinstance(item.right, ast.Name) and item.right.id == width):
        simple = item.left
        divide = type(item.op)
    match simple:
        case ast.Call(ast.Name('sum'), [ast.Subscript(ast.Name(seq),
                       ast.Slice(lower, upper, None))], []) if signals == [seq]:
            include_last = bounds(domain, lower, upper, xs, width, index)
            if include_last is None:
                return None
        case _:
            if 'zip' in names:
                return None
            from .rolling import plan
            return plan(item, signals, width, index, domain, location)

    if location:
        from .explain import report
        report(location, 'moving window | adjacent windows share w - 1 samples. '
               'S[k+1] = S[k] - x[k] + x[k+w].')
        if divide:
            report(location, 'keep the integer sum exact and divide each output separately')

    def run(values, w):
        frame = sys._getframe(1)
        namespace, fallback = frame.f_globals, frame.f_builtins
        del frame
        for key, expected in (('range', range), ('len', len), ('sum', sum)):
            kind = type if key == 'range' else type(sys.getsizeof)
            if (namespace.get(key, fallback.get(key)) is not expected
                    or type(expected) is not kind or expected.__module__ != 'builtins'
                    or expected.__name__ != key):
                if location:
                    report(location, f'original Python | changed {key} binding')
                return None
        if ((type(values) is not list and type(values) is not tuple)
                or type(w) is not int or w < 16 or w > len(values) - 32):
            if location:
                report(location, 'original Python | input type or insufficient overlap')
            return None
        end = len(values) if include_last else len(values) - 1
        for x in values:
            if type(x) is not int:
                if location:
                    report(location, 'original Python | exact integer samples required')
                return None
        total = 0
        for i in range(w):
            total += values[i]
        # Choose the output operation once, outside the sample loop.
        try:
            if divide is ast.Div:
                result = [total / w]
                for i in range(w, end):
                    total += values[i] - values[i-w]
                    result.append(total / w)
            elif divide is ast.FloorDiv:
                result = [total // w]
                for i in range(w, end):
                    total += values[i] - values[i-w]
                    result.append(total // w)
            else:
                result = [total]
                for i in range(w, end):
                    total += values[i] - values[i-w]
                    result.append(total)
        except OverflowError:
            # Replay the original expression for Python's exception location.
            return None
        if location:
            report(location, f'reduced | {len(result):,} slices of width {w} '
                   f'replaced by one initial sum and {end-w:,} updates')
        return result
    return run


def bounds(domain, lower, upper, xs, width, index):
    # Couple the bounds to the slice. Only two equivalent index origins
    # are recognized. The trailing spelling may omit the last full window.
    match domain, lower, upper:
        case (ast.Call(ast.Name('range'), [ast.Name(start), stop], []),
              ast.BinOp(ast.Name(i), ast.Sub(), ast.Name(w)), ast.Name(j)
              ) if start == w == width and i == j == index:
            forward = False
        case (ast.Call(ast.Name('range'), [stop], []), ast.Name(i),
              ast.BinOp(ast.Name(j), ast.Add(), ast.Name(w))
              ) if w == width and i == j == index:
            forward = True
        case _:
            return None
    include_last = False
    match stop:
        case ast.BinOp(end, ast.Add(), ast.Constant(one)) if type(one) is int and one == 1:
            stop = end
            include_last = True
    if forward:
        match stop:
            case ast.BinOp(end, ast.Sub(), ast.Name(w)) if w == width:
                stop = end
            case _:
                return None
    match stop:
        case ast.Call(ast.Name('len'), [ast.Name(seq)], []) if seq == xs:
            pass
        case _:
            return None
    return include_last
