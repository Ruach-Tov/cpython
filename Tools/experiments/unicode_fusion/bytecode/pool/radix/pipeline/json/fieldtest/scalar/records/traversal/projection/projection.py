"""Opt-in compiler for one trusted Python function using default json.dumps."""
import _json
import ast
import json

_native = getattr(_json, '_weave_project', None)
_dumps = json.dumps
_encoder = json._default_encoder
_encode = json.JSONEncoder.encode
_iter = json.JSONEncoder.iterencode
_escape = json.encoder.encode_basestring_ascii
_ops = {ast.Add: 2, ast.Sub: 3, ast.Mult: 4}


def describe(fn):
    match fn.body:
        case [ast.Return(ast.Call(ast.Attribute(ast.Name('json'), 'dumps'),
                                  [ast.ListComp(ast.Dict(labels, values), [loop])], []))]:
            pass
        case _:
            return
    arg = fn.args.args[0].arg
    if (arg == 'json' or loop.ifs or loop.is_async or
        not isinstance(loop.target, ast.Name) or not isinstance(loop.iter, ast.Name)
        or loop.iter.id != arg or len(labels) != 2 or
        not all(isinstance(k, ast.Constant) and type(k.value) is str for k in labels)
        or labels[0].value == labels[1].value):
        return

    def key(node):
        match node:
            case ast.Subscript(ast.Name(name), ast.Constant(str(field))) if name == loop.target.id:
                return field
        raise ValueError

    inputs = []
    code = bytearray()

    def emit(node):
        if isinstance(node, ast.BinOp) and type(node.op) in _ops:
            emit(node.left)
            emit(node.right)
            code.extend((_ops[type(node.op)], 0))
        else:
            field = key(node)
            if field not in inputs:
                inputs.append(field)
            if len(inputs) > 2:
                raise ValueError
            code.extend((1, inputs.index(field)))

    try:
        direct = key(values[0])
        emit(values[1])
    except ValueError:
        return
    # Same row VM as multiformat. SUM into zero starts fresh per output row.
    code.extend((5, 0))
    if len(inputs) != 2 or len(code) > 64:
        return
    return (direct, *inputs, '{' + _escape(labels[0].value) + ': ',
            ', ' + _escape(labels[1].value) + ': ', bytes(code))


def compile_source(source):
    """Compile trusted source. Return (selected callable, ordinary function, plan)."""
    tree = ast.parse(source)
    match tree.body:
        case [ast.FunctionDef() as fn]:
            pass
        case _:
            raise ValueError('expected one function')
    a = fn.args
    if (fn.decorator_list or fn.type_params or a.posonlyargs or len(a.args) != 1
            or a.kwonlyargs or a.defaults or a.vararg or a.kwarg):
        raise ValueError('expected one ordinary argument')
    scope = {'json': json}
    exec(compile(tree, '<projection>', 'exec'), scope)
    original = scope[fn.name]
    plan = describe(fn)
    if plan is None or _native is None or fn.name == 'json':
        return original, original, None
    direct, left, right, first, second, code = plan

    def run(rows, /):
        if (scope['json'] is json and json.dumps is _dumps and
                json._default_encoder is _encoder and type(_encoder) is json.JSONEncoder
                and json.JSONEncoder.encode is _encode and json.JSONEncoder.iterencode is _iter
                and json.encoder.encode_basestring_ascii is _escape):
            state = _encoder.__dict__
            if (len(state) == 6 and state.get('skipkeys') is False and
                    state.get('ensure_ascii') is True and state.get('check_circular') is True
                    and state.get('allow_nan') is True and state.get('sort_keys') is False
                    and state.get('indent', False) is None):
                result = _native(rows, direct, left, right, first, second, code)
                if result is not None:
                    return result
        return original(rows)
    return run, original, plan
