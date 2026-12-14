"""Compile a logical projection once, then choose its source and destination."""
import ast
import csv
from dataclasses import dataclass
from functools import partial
import io
import json
import _json

from unified import compile_plan, Bound, _EXCEL

LITERAL, DECIMAL, CSV_TEXT, JSON_TEXT, CSV_SINGLE = range(1, 6)


def csv_line(values):
    buf = io.StringIO(newline='')
    csv.writer(buf, dialect=_EXCEL).writerow(values)
    return buf.getvalue()


@dataclass(frozen=True)
class Projection:
    plan: object
    names: tuple
    text: tuple
    columns: tuple

    def output(self, destination, header=True):
        if destination == 'csv':
            strings = [csv_line(self.names) if header else '', '', '']
        elif destination == 'json':
            strings = ['[', ', ', ']']
        else:
            raise ValueError('expected csv or json')
        code = bytearray()

        def literal(s):
            if not s:
                return
            if s not in strings:
                strings.append(s)
            code.extend((LITERAL, strings.index(s)))

        for i, (is_text, slot) in enumerate(self.columns):
            if destination == 'csv':
                literal(',' if i else '')
                op = CSV_SINGLE if len(self.names) == 1 else CSV_TEXT
            else:
                literal((', ' if i else '{') + json.dumps(self.names[i]) + ': ')
                op = JSON_TEXT
            code.extend((op if is_text else DECIMAL, slot))
        literal('\r\n' if destination == 'csv' else '}')
        return tuple(strings), self.text, bytes(code)

    def bind(self, source, destination, *, header=True):
        plan = self.plan
        spec = self.output(destination, header)
        keys = tuple(path[0] for path in plan.paths)
        if source == 'csv':
            def native(doc):
                if csv.get_dialect('excel') is not _EXCEL:
                    return NotImplemented
                try:
                    return _json._csv_output(plan.program, doc, keys,
                                             csv.field_size_limit(), spec)
                except UnicodeEncodeError:
                    return NotImplemented

            def rows(doc):
                return csv.DictReader(io.StringIO(doc, newline=''), dialect=_EXCEL)
        elif source == 'json':
            decoder = json.JSONDecoder()
            decoder.scan_once = partial(decoder.scan_once, _demand=plan.program, _emit=spec)

            def native(doc):
                if doc.startswith('\ufeff'):
                    return NotImplemented
                try:
                    return decoder.decode(doc)
                except (NotImplementedError, RecursionError):
                    return NotImplemented

            rows = json.loads
        else:
            raise ValueError('expected csv or json')

        def selected(doc):
            for row in rows(doc):
                pc = plan.roots[0]
                while pc >= 2:
                    pos = 3 * (pc-2)
                    test = int(row[keys[plan.graph[pos]]])
                    pc = plan.graph[pos + 1 + bool(test)]
                if not pc:
                    continue
                values = plan.evaluate([row], lambda r, path: int(r[path[0]]))
                yield [row[self.text[i]] if text else values[i]
                       for text, i in self.columns]

        def reference(doc):
            if destination == 'json':
                return json.dumps([dict(zip(self.names, vals)) for vals in selected(doc)])
            buf = io.StringIO(newline='')
            writer = csv.writer(buf, dialect=_EXCEL)
            if header:
                writer.writerow(self.names)
            writer.writerows(selected(doc))
            return buf.getvalue()

        return Bound(plan, native, reference)


def project(*columns, where=None, aliases=None):
    """Columns are (label, 'text', key) or (label, 'int', expression).
    Numeric aliases map identifiers to physical keys. Tests use int conversion.
    """
    if not 1 <= len(columns) <= 48:
        raise ValueError('expected 1 to 48 columns')
    names, text, formulas, fields, slots = [], [], [], {}, []
    aliases = dict(aliases or {})

    def collect(expr):
        if type(expr) is not str:
            raise ValueError('expected expression text')
        root = ast.parse(expr, mode='eval')
        for node in ast.walk(root):
            if isinstance(node, ast.Lambda):
                raise ValueError('expected a single predicate')
            if isinstance(node, ast.Name):
                fields[node.id] = (aliases.get(node.id, node.id),)

    if where is not None:
        collect(where)
    for label, kind, value in columns:
        if type(label) is not str or label in names or type(value) is not str:
            raise ValueError('expected distinct string labels and string operands')
        names.append(label)
        if kind == 'int':
            collect(value)
            pool = formulas
        elif kind == 'text':
            pool = text
        else:
            raise ValueError('expected text or int')
        if value not in pool:
            pool.append(value)
        slots.append((kind == 'text', pool.index(value)))
    if len(formulas) > 16 or len(text) > 32:
        raise ValueError('at most 16 unique formulas and 32 text sources')
    plan = compile_plan(fields, *(formulas or ['0']), where=where)
    return Projection(plan, tuple(names), tuple(text), tuple(slots))
