"""Recognize closed, single-pass integer reductions and projections in the main script."""
import ast
import keyword
import sys
from types import ModuleType

from .explain import report

_SUM = sum
_INT = int
_OPS = {ast.Add: '+', ast.Sub: '-', ast.Mult: '*'}
_COMPARE = (ast.Lt, ast.LtE, ast.Eq, ast.NotEq, ast.Gt, ast.GtE)


class Unsupported(Exception):
    pass


class Fields:
    def __init__(self, row, kind):
        self.row = row
        self.kind = kind
        self.attributes = set()
        self.children = set()
        self.tests = {}

    def read(self, node):
        if self.kind in ('csv', 'xml'):
            match node:
                case ast.Call(ast.Name('int'), [operand], []):
                    node = operand
                case _:
                    raise Unsupported
        if self.kind == 'xml':
            match node:
                case ast.Call(ast.Attribute(ast.Name(name), 'findtext'),
                              [ast.Constant(key)], []):
                    group = self.children
                case ast.Attribute(ast.Call(ast.Attribute(ast.Name(name), 'find'),
                                            [ast.Constant(key)], []), 'text'):
                    group = self.children
                case ast.Subscript(ast.Attribute(ast.Name(name), 'attrib'), ast.Constant(key)):
                    group = self.attributes
                case ast.Call(ast.Attribute(ast.Name(name), 'get'), [ast.Constant(key)], []):
                    group = self.attributes
                case _:
                    raise Unsupported
        else:
            match node:
                case ast.Subscript(ast.Name(name), ast.Constant(key)):
                    group = self.children
                case _:
                    raise Unsupported
        if (name != self.row or type(key) is not str or not key.isascii()
                or not key.isidentifier() or keyword.iskeyword(key)):
            raise Unsupported
        group.add(key)
        if self.attributes & self.children:
            raise Unsupported
        return key

    def expression(self, node):
        if isinstance(node, ast.BinOp) and type(node.op) in _OPS:
            return self.read(node.left) + _OPS[type(node.op)] + self.read(node.right)
        return self.read(node)

    def condition(self, node, depth=0):
        if depth > 8:
            raise Unsupported
        match node:
            case ast.BoolOp(op, values):
                sep = ' and ' if isinstance(op, ast.And) else ' or '
                return '(' + sep.join(self.condition(v, depth+1) for v in values) + ')'
            case ast.UnaryOp(ast.Not(), child):
                return '(not ' + self.condition(child, depth+1) + ')'
            case ast.Compare(left, [op], [right]) if type(op) in _COMPARE:
                match right:
                    case ast.Constant(value) if type(value) is int:
                        rhs = value
                    case ast.UnaryOp(ast.USub(), ast.Constant(value)) if type(value) is int:
                        rhs = -value
                    case _:
                        raise Unsupported
                if not -(1 << 63) <= rhs < (1 << 63):
                    raise Unsupported
                key = self.read(left)
                comparison = (_COMPARE.index(type(op)), rhs)
            case _:
                key = self.read(node)
                comparison = None
        if self.tests.setdefault(key, comparison) != comparison:
            raise Unsupported
        return key


def reduction(fn):
    args = fn.args
    if (len(args.args) != 1 or args.posonlyargs or args.kwonlyargs or
            args.vararg or args.kwarg or args.defaults or fn.decorator_list or
            fn.type_params or args.args[0].annotation or fn.returns):
        return
    param = args.args[0].arg
    body = fn.body
    local = None
    if len(body) in (2, 4):
        match body[0]:
            case ast.Assign([ast.Name(name)], value):
                local, source = name, value
                body = body[1:]
            case _:
                return
    dest = 'sum'
    uses_sum = False
    names = [param]
    match body:
        case [ast.Return(ast.Call(ast.Name('sum'), [ast.GeneratorExp(
                item, [ast.comprehension(ast.Name(row), iterable, tests, 0)])], []))]:
            uses_sum = True
            names.append('sum')
        case [ast.Return(ast.ListComp(item, [ast.comprehension(
                ast.Name(row), iterable, tests, 0)]))]:
            dest = 'tuple-list' if isinstance(item, ast.Tuple) else 'list'
        case [ast.Assign([ast.Name(acc)], ast.Constant(zero)),
              ast.For(ast.Name(row), iterable, [update], []),
              ast.Return(ast.Name(result))]:
            tests = []
            if isinstance(update, ast.If) and not update.orelse and len(update.body) == 1:
                tests = [update.test]
                update = update.body[0]
            match update:
                case ast.AugAssign(ast.Name(target), ast.Add(), item):
                    if type(zero) is not int or zero != 0 or not acc == target == result:
                        return
                case _:
                    return
            names.append(acc)
        case _:
            return
    names.append(row)
    if local is not None:
        if not isinstance(iterable, ast.Name) or iterable.id != local:
            return
        names.append(local)
        iterable = source
    module = None
    newline = False
    match iterable:
        case ast.Name(name) if name == param:
            kind = 'dict'
        case ast.Call(ast.Attribute(ast.Name('json'), 'loads'), [ast.Name(name)], []) if name == param:
            names.append('json')
            kind = 'json'
        case ast.Call(ast.Attribute(ast.Name('csv'), 'DictReader'),
                      [ast.Call(ast.Attribute(ast.Name('io'), 'StringIO'),
                                [ast.Name(name)], options)], []) if name == param:
            if options:
                match options:
                    case [ast.keyword('newline', ast.Constant(''))]:
                        newline = True
                    case _:
                        return
            names.extend(('csv', 'io', 'int'))
            kind = 'csv'
        case ast.Call(ast.Attribute(ast.Call(ast.Attribute(ast.Name(module), 'fromstring'),
                      [ast.Name(name)], []), 'findall'), [ast.Constant('row')], []) if name == param:
            names.extend((module, 'int'))
            kind = 'xml'
        case _:
            return
    if len(set(names)) != len(names):
        return
    fields = Fields(row, kind)
    items = item.elts if dest == 'tuple-list' else [item]
    if not 1 <= len(items) <= 16 or len(tests) > 8:
        return
    try:
        expressions = tuple(fields.expression(expr) for expr in items)
        where = ' and '.join(fields.condition(test) for test in tests) or None
    except Unsupported:
        return
    # Repeated raw reads from one decoded object must alias, even for
    # integers outside the small integer cache. Replaying preserves this.
    if kind == 'json' and dest == 'tuple-list':
        direct = [expr for expr in expressions if expr.isidentifier()]
        if len(set(direct)) != len(direct):
            return
    comparisons = {k: v for k, v in fields.tests.items() if v is not None}
    return (kind, dest, expressions, where, comparisons, fields.attributes), uses_sum, module, newline


def decoder_guard():
    # As in the original import experiment, snapshot before user code runs.
    import json
    loads = json.loads
    code = loads.__code__
    defaults = loads.__kwdefaults__.copy()
    decoder = json._default_decoder
    cls = json.JSONDecoder
    decode, raw_decode = cls.decode, cls.raw_decode
    scan = decoder.scan_once

    def unchanged(module):
        return (module is json and type(module) is ModuleType
                and vars(module).get('loads') is loads and loads.__code__ is code
                and loads.__kwdefaults__ == defaults
                and vars(module).get('_default_decoder') is decoder
                and type(decoder) is cls and vars(module).get('JSONDecoder') is cls
                and vars(cls).get('decode') is decode
                and vars(cls).get('raw_decode') is raw_decode
                and 'decode' not in vars(decoder) and 'raw_decode' not in vars(decoder)
                and vars(decoder).get('scan_once') is scan)
    return unchanged


def input_guard(kind, module, newline):
    if kind == 'dict':
        return lambda ns, data: type(data) in (list, tuple)
    if kind == 'json':
        unchanged = decoder_guard()
        return lambda ns, data: (type(data) is str and unchanged(ns.get('json'))
                                 and data[:64].lstrip(' \r\t\n').startswith('['))
    if kind == 'csv':
        import csv
        import io
        reader, stream = csv.DictReader, io.StringIO
        init, advance = reader.__init__, reader.__next__
        low, dialect, limit = csv.reader, csv.get_dialect, csv.field_size_limit
        try:
            excel = dialect('excel')
        except csv.Error:
            return lambda ns, data: False

        def check(ns, data):
            if (type(data) is not str or ns.get('csv') is not csv or ns.get('io') is not io
                    or (not newline and data.count('\r') != data.count('\r\n'))):
                return False
            try:
                return (vars(csv).get('DictReader') is reader and vars(io).get('StringIO') is stream
                        and vars(csv).get('reader') is low and vars(csv).get('get_dialect') is dialect
                        and vars(csv).get('field_size_limit') is limit and dialect('excel') is excel
                        and reader.__init__ is init and reader.__next__ is advance)
            except csv.Error:
                return False
        return check
    from xml.etree import ElementTree as et
    parse, parser, builder = et.fromstring, et.XMLParser, et.TreeBuilder
    code = parse.__code__

    def check(ns, data):
        return (type(data) is str and ns.get(module) is et and vars(et).get('fromstring') is parse
                and parse.__code__ is code and vars(et).get('XMLParser') is parser
                and vars(et).get('TreeBuilder') is builder)
    return check


def recognize(fn, location):
    spec = reduction(fn)
    if spec is None:
        return
    plan, uses_sum, module, newline = spec
    kind, dest, expressions, where, comparisons, _ = plan
    try:
        check = input_guard(kind, module, newline)
    except (ImportError, AttributeError):
        return
    native = None

    def decline(reason):
        if location:
            report(location, f'original Python | {reason}')

    def run(data):
        nonlocal native
        if native is False or sys.gettrace() or sys.getprofile():
            return None
        frame = sys._getframe(1)
        ns, builtins = frame.f_globals, frame.f_builtins
        del frame
        if uses_sum and ns.get('sum', builtins.get('sum')) is not _SUM:
            return decline('changed sum')
        if kind in ('csv', 'xml') and ns.get('int', builtins.get('int')) is not _INT:
            return decline('changed int')
        if not check(ns, data):
            return decline(f'{kind} input or decoder guard')
        if native is None:
            try:
                from _weave_core import weave
                native = weave.inferred(*plan)
            except (ImportError, AttributeError, ValueError, SyntaxError, NotImplementedError):
                native = False
                return decline('Core unavailable or unsupported expression')
        # Only the original statements preserve arbitrary Python operands,
        # exception order and side effects after a failed speculation.
        try:
            value = native(data)
        except (ValueError, OverflowError, RecursionError, NotImplementedError, SyntaxError):
            return decline('reader error')
        if value is NotImplemented:
            return decline('record guard')
        if location:
            condition = ''
            if where:
                ops = ('<', '<=', '==', '!=', '>', '>=')
                detail = ' '.join(f'{key}{ops[op]}{rhs}' for key, (op, rhs) in comparisons.items())
                condition = f' | filtered by {where}' + (f' ({detail})' if detail else '')
            report(location, f'Core {kind} -> {dest} | inferred {", ".join(expressions)}{condition}')
        return value
    return run
