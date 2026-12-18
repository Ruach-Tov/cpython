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
        self.text_attributes = set()
        self.text_children = set()

    def text_key(self, node):
        if self.kind != 'xml':
            match node:
                case ast.Subscript(ast.Name(row), ast.Constant(str(key))) if row == self.row:
                    return key
            raise Unsupported
        match node:
            case ast.Call(ast.Attribute(ast.Name(row), 'findtext'), [ast.Constant(str(key))], []):
                self.text_children.add(key)
            case (ast.Subscript(ast.Attribute(ast.Name(row), 'attrib'), ast.Constant(str(key))) |
                  ast.Call(ast.Attribute(ast.Name(row), 'get'), [ast.Constant(str(key))], [])):
                self.text_attributes.add(key)
            case _:
                raise Unsupported
        if row != self.row or not key.isascii() or not key.isidentifier():
            raise Unsupported
        return key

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


def joined_rows(node):
    """Peel optional strict UTF-8 encoding and literal wrappers off a join."""
    destination = 'html'
    match node:
        case ast.Call(ast.Attribute(inner, 'encode'), args, []):
            if args and not (len(args) == 1 and isinstance(args[0], ast.Constant)
                             and args[0].value in ('utf-8', 'utf8', 'UTF-8')):
                raise Unsupported
            node, destination = inner, 'html-utf8'
    prefix = suffix = ''
    for _ in range(2):
        match node:
            case ast.BinOp(ast.Constant(str(value)), ast.Add(), inner):
                prefix += value
                node = inner
            case ast.BinOp(inner, ast.Add(), ast.Constant(str(value))):
                suffix = value + suffix
                node = inner
            case _:
                break
    match node:
        case ast.Call(ast.Attribute(ast.Constant(str(separator)), 'join'),
                      [ast.GeneratorExp(item, generators) | ast.ListComp(item, generators)], []):
            if isinstance(item, ast.JoinedStr):
                return destination, (prefix, separator, suffix), item, generators
    raise Unsupported


def template(item, fields):
    """Retain the order of escapes and arithmetic without evaluating user code."""
    parts = []
    expressions = []
    escaped = False
    for part in item.values:
        match part:
            case ast.Constant(str(value)):
                parts.append(('literal', value))
            case ast.FormattedValue(value, -1, None):
                match value:
                    case ast.Call(ast.Attribute(ast.Name('html'), 'escape'),
                                  [operand, *args], options):
                        key = fields.text_key(operand)
                        match args, options:
                            case [], []:
                                quote = True
                            case [ast.Constant(bool(flag))], []:
                                quote = flag
                            case [], [ast.keyword('quote', ast.Constant(bool(flag)))]:
                                quote = flag
                            case _:
                                raise Unsupported
                        parts.append(('escape' if quote else 'noquote', key))
                        escaped = True
                    case _:
                        expr = fields.expression(value)
                        if expr not in expressions:
                            expressions.append(expr)
                        parts.append(('decimal', expressions.index(expr)))
            case _:
                raise Unsupported
    if not escaped or len(expressions) > 16 or len(parts) > 240:
        raise Unsupported
    return tuple(expressions or ['0']), tuple(parts)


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
    render = None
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
        case [ast.Return(value)]:
            try:
                dest, render, item, generators = joined_rows(value)
            except Unsupported:
                return
            match generators:
                case [ast.comprehension(ast.Name(row), iterable, tests, 0)]:
                    names.append('html')
                case _:
                    return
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
        if render:
            if kind not in ('csv', 'json', 'xml'):
                return
            expressions, parts = template(item, fields)
            render = render, parts
        else:
            expressions = tuple(fields.expression(expr) for expr in items)
        where = ' and '.join(fields.condition(test) for test in tests) or None
    except Unsupported:
        return
    if render and kind == 'xml':
        # A selector has a single interpretation in the event reader.
        if (fields.text_children & fields.text_attributes or
                (fields.text_children | fields.text_attributes) & (fields.children | fields.attributes)):
            return
        fields.attributes.update(fields.text_attributes)
    # Repeated raw reads from one decoded object must alias, even for
    # integers outside the small integer cache. Replaying preserves this.
    if kind == 'json' and render and any(e in fields.tests for e in expressions):
        return  # a projected boolean must keep its spelling
    if kind == 'json' and dest == 'tuple-list':
        direct = [expr for expr in expressions if expr.isidentifier()]
        if len(set(direct)) != len(direct):
            return
    comparisons = {k: v for k, v in fields.tests.items() if v is not None}
    return (kind, dest, expressions, where, comparisons, fields.attributes, render), uses_sum, module, newline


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
    kind, dest, expressions, where, comparisons, _, render = plan
    try:
        check = input_guard(kind, module, newline)
        if render:
            import html
            escape = html.escape
            code, defaults = escape.__code__, escape.__defaults__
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
        if render and (ns.get('html') is not html or vars(html).get('escape') is not escape
                       or escape.__code__ is not code or escape.__defaults__ is not defaults):
            return decline('changed html.escape')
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
            operations = list(expressions)
            if render:
                if operations == ['0']:
                    operations.clear()
                operations.extend(f'html.escape({key})' for op, key in render[1]
                                  if op in ('escape', 'noquote'))
            report(location, f'Core {kind} -> {dest} | inferred {", ".join(operations)}{condition}')
        return value
    return run
