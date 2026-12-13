"""Opt-in lowering of a trusted Python expression on Weave Pipeline v1."""
import ast
import dis
import importlib.util
import json
import sys
from pathlib import Path

spec = importlib.util.spec_from_file_location('_json', Path(__file__).with_name('bridge.so'))
backend = importlib.util.module_from_spec(spec)
spec.loader.exec_module(backend)
READ, CONST, ADD, MUL, FIELD, TEXT = range(6)
DUMPS = json.dumps
ENCODER = json._default_encoder
ENCODE = json.JSONEncoder.encode
INT = int


class Unsupported(Exception):
    pass


def require(condition):
    if not condition:
        raise Unsupported


def number(node):
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub):
        return -number(node.operand)
    require(isinstance(node, ast.Constant) and type(node.value) is int)
    return node.value


def named(node, name):
    return isinstance(node, ast.Name) and node.id == name


def lower(node, fn):
    require(isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
            and named(node.func.value, 'json') and node.func.attr == 'dumps'
            and len(node.args) == 1 and not node.keywords)
    comp = node.args[0]
    require(isinstance(comp, ast.ListComp) and len(comp.generators) == 1
            and isinstance(comp.elt, ast.JoinedStr))
    gen = comp.generators[0]
    require(not gen.ifs and not gen.is_async and named(gen.iter, 'rows')
            and isinstance(gen.target, ast.Name) and gen.target.id not in ('int', 'json'))
    ops = [i for i in dis.get_instructions(fn)
           if i.opname in ('WEAVE_PARSE', 'WEAVE_ARITH', 'BUILD_WEAVE')]
    require(ops and ops[-1].opname == 'BUILD_WEAVE')
    plan = fn.__code__.co_consts[ops.pop().arg >> 4]
    require(len(plan) == len(comp.elt.values))
    ops.reverse()
    tape = []

    def emit(expr):
        if isinstance(expr, ast.BinOp):
            require(isinstance(expr.op, (ast.Add, ast.Mult)))
            emit(expr.left)
            emit(expr.right)
            require(ops and ops[-1].opname == 'WEAVE_ARITH')
            arg = ops.pop().arg
            require(arg == (4 if isinstance(expr.op, ast.Add) else 8))
            tape.append((ADD if arg == 4 else MUL, 0, None, None))
        elif isinstance(expr, ast.Call):
            require(named(expr.func, 'int') and not expr.keywords and len(expr.args) in (1, 2))
            sub = expr.args[0]
            require(isinstance(sub, ast.Subscript) and named(sub.value, gen.target.id)
                    and isinstance(sub.slice, ast.Slice) and sub.slice.step is None)
            require(ops and ops[-1].opname == 'WEAVE_PARSE')
            arg = ops.pop().arg
            base = number(expr.args[1]) if len(expr.args) == 2 else 10
            require(arg & 64 and arg & 63 == base)
            lo, hi = sub.slice.lower, sub.slice.upper
            tape.append((READ, arg, number(lo) if lo else None, number(hi) if hi else None))
        else:
            tape.append((CONST, number(expr), None, None))

    for field, program in zip(comp.elt.values, plan):
        if isinstance(field, ast.Constant):
            require(type(program) is str and program == field.value)
            tape.append((TEXT, 0, backend.encode_basestring_ascii(program)[1:-1], None))
        else:
            require(isinstance(field, ast.FormattedValue) and field.conversion == -1
                    and type(program) is tuple and len(program) == 2)
            emit(field.value)
            tape.append((FIELD, program[1], None, None))
    require(not ops and len(tape) <= 128)
    return tuple(tape)


def compile_query(source):
    """Trusted code only. Compile once, then call the result on input batches."""
    node = ast.parse(source, mode='eval').body
    namespace = {'json': json, 'int': INT}
    fn = eval(compile(ast.fix_missing_locations(ast.Expression(
        ast.Lambda(ast.arguments(posonlyargs=[], args=[ast.arg(arg='rows')],
                                 kwonlyargs=[], kw_defaults=[], defaults=[]), node))),
        '<weave-json>', 'eval'), namespace)
    try:
        tape = lower(node, fn)
    except Unsupported:
        return fn

    def run(rows):
        if (json.dumps is DUMPS and json._default_encoder is ENCODER
                and json.JSONEncoder.encode is ENCODE and namespace.get('int') is INT
                and namespace.get('json') is json and not sys.gettrace()
                and not sys.getprofile()):
            result = backend.try_weave(rows, tape)
            if result is not None:
                return result
        return fn(rows)
    run.tape = tape
    run.original = fn
    return run
