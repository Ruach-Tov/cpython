"""One integer expression, four producers and four destinations."""
from array import array
import csv
from dataclasses import dataclass
import io
import json
from xml.etree import ElementTree as ET

if __package__ == "_weave_core":
    from . import _unified, _xml
    from .arrays import Matrix, INTEGER_RESULT
    from .transduce import project
    from .prover import optimize
    from .unified import _EXCEL
else:
    import _unified
    from arrays import Matrix, INTEGER_RESULT
    from transduce import project
    from prover import optimize
    from unified import _EXCEL

_report = None
if __package__ == "_weave_core":
    import sys
    if sys._xoptions.get("weave") == "explain":
        from _weave.explain import report as _report


SOURCES = ('dict', 'json', 'csv', 'xml')
DESTINATIONS = ('sum', 'json', 'csv', 'array')


@dataclass(frozen=True)
class Binding:
    projection: object
    source: str
    destination: str
    reader: object

    @property
    def program(self):
        return self.projection.plan.program

    @property
    def proof(self):
        return self.projection.proof

    def row_text(self):
        """Successful native row, excluding the header and inter-row separator."""
        if self.destination not in ('csv', 'json'):
            raise ValueError('requires a text destination')
        return self.proof.row_text(self.projection.output(self.destination))

    def native(self, data):
        if self.source != 'dict' and type(data) is not str:
            raise TypeError('expected a complete str document')
        if self.source == 'dict' and type(data) not in (list, tuple):
            raise TypeError('expected a list or tuple of mappings')
        try:
            result = self.reader(data)
        except (UnicodeEncodeError, RecursionError):
            return NotImplemented
        if result is NotImplemented:
            return result
        if self.destination == 'sum':
            return result[0]
        if self.destination == 'array':
            return memoryview(result).cast('d')
        return result

    def __call__(self, data):
        result = self.native(data)
        if _report is not None:
            decision = "declined | replay in Python" if result is NotImplemented else "accepted"
            _report(f"Core {self.source} -> {self.destination}", decision)
        return self.replay(data) if result is NotImplemented else result

    def replay(self, data):
        """Reference interpreter for the same logical instructions."""
        if self.source == 'json':
            rows = json.loads(data)
        elif self.source == 'csv':
            rows = csv.DictReader(io.StringIO(data, newline=''), dialect=_EXCEL)
        elif self.source == 'xml':
            rows = ET.fromstring(data).findall('row')
        else:
            rows = data
        p = self.projection.plan
        name, = self.projection.names

        def values():
            for row in rows:
                def read(obj, path):
                    key, = path
                    if self.source == 'xml':
                        child = obj.find(key)
                        return int(None if child is None else child.text or '')
                    return int(obj[key])
                yield p.evaluate((row,), read)[0]

        if self.destination == 'sum':
            return sum(values())
        if self.destination == 'array':
            return memoryview(array('d', values()))
        if self.destination == 'json':
            return json.dumps([{name: x} for x in values()])
        out = io.StringIO(newline='')
        writer = csv.writer(out, dialect=_EXCEL)
        writer.writerow([name])
        writer.writerows((v,) for v in values())
        return out.getvalue()


@dataclass(frozen=True)
class Core:
    projection: object

    @property
    def program(self):
        return self.projection.plan.program

    @property
    def proof(self):
        return self.projection.proof

    def bind(self, source, destination):
        if source not in SOURCES or destination not in DESTINATIONS:
            raise ValueError('unknown producer or destination')
        p = self.projection
        plan = p.plan
        if source in ('json', 'csv'):
            if destination == 'sum':
                reader = getattr(plan, source)().native
            elif destination == 'array':
                reader = Matrix(p, source).native
            else:
                reader = p.bind(source, destination).native
        else:
            if destination == 'sum':
                spec = None
            elif destination == 'array':
                spec = (), bytes((INTEGER_RESULT, 0)), 8, 0
            else:
                spec = p.output(destination)
            if source == 'dict':
                def reader(rows):
                    return _unified.records(plan.program, rows, spec)
            else:
                def reader(doc):
                    target = _unified.target(plan.program, 'row', 0, spec)
                    if __package__ == "_weave_core":
                        parser = _xml.XMLParser(target=target)
                    else:
                        parser = ET.XMLParser(target=target)
                    parser._select_text(_unified.TEXT, True)
                    parser._select_events(_unified.EVENTS)
                    return ET.fromstring(doc, parser=parser)
        return Binding(p, source, destination, reader)


def compile(expression, *, label='total'):
    projection = project((label, 'int', expression))
    if not projection.plan.paths:
        raise ValueError('expected at least one input field')
    return Core(optimize(projection))


def _numeric_module():
    if __package__ == "_weave_core":
        from . import numeric_plan
    else:
        import numeric_plan
    return numeric_plan


def compile_numeric(expression, *, destination='str', policy=None):
    """Compile a closed numeric expression under an explicit rounding policy."""
    return _numeric_module().compile_numeric(
        expression, destination=destination, policy=policy)


def explain(binding):
    """Disassemble actual compiled words without reading user data."""
    if not isinstance(binding, (Core, Binding)):
        if isinstance(binding, _numeric_module().Numeric):
            return binding.explain()
        raise TypeError("expected a Weave plan or binding")
    p = binding.projection.plan
    proof = binding.proof
    fields = [key for key, in p.paths]
    lines = ['Required fields  ' + ', '.join(fields),
             'Program  ' + proof.code.hex(' ')]
    for i in range(0, len(proof.code), 2):
        op, arg = proof.code[i:i+2]
        name = ('', 'LOAD', 'ADD', 'SUB', 'MUL', 'SUM', 'ZERO', 'CHECK')[op]
        if op in (1, 7):
            name += ' ' + fields[arg]
        if op == 5 and isinstance(binding, Binding) and binding.destination != 'sum':
            name += ' into a fresh accumulator per row'
        lines.append(f'  {i:02}  {name}')
    value = proof.result
    decimal = value.decimal()
    lines.extend(['Guards  required fields present and valid for int64',
                  f'Row integer  {value.bounds}, truth {value.truth}',
                  f'Decimal  {"".join(sorted(decimal.alphabet))!r}, '
                  f'length {decimal.length}, width {decimal.width} byte'])
    if proof.validation_only:
        lines.append('Validation only  ' + ', '.join(k for k, in proof.validation_only))
    if isinstance(binding, Binding):
        if binding.destination in ('json', 'csv'):
            row = binding.row_text()
            if row.literal is not None:
                lines.append(f'Constant row  {row.literal!r}')
        if binding.source == 'dict':
            lines.append('Layout  guard Unicode keys and recheck cached slots on each row')
        source = {
            'dict': 'exact dictionaries with Unicode keys and integer values',
            'json': 'JSON array, selected numeric fields',
            'csv': 'Excel CSV, columns resolved from the header',
            'xml': 'XML row elements, direct child text',
        }[binding.source]
        target = {
            'sum': 'one Python integer',
            'json': 'JSON array, field ' + repr(binding.projection.names[0]),
            'csv': 'CSV with header ' + repr(binding.projection.names[0]),
            'array': 'contiguous native float64 memoryview',
        }[binding.destination]
        lines.extend(['Producer  ' + source, 'Destination  ' + target,
                      'Arithmetic  signed 64-bit with exact integer continuation',
                      'On decline  discard private output and replay in Python'])
    return '\n'.join(lines)


def inferred(source, destination, expressions, where, comparisons, attributes, render=None):
    """Build a native-only reader. The caller retains the original Python body."""
    from .readers import decoder_for
    from dataclasses import replace

    projection = project(*[(str(i), 'int', expr) for i, expr in enumerate(expressions)],
                         where=where)
    plan = projection.plan
    if comparisons:
        tests = tuple((plan.paths.index((key,)), op, rhs)
                      for key, (op, rhs) in comparisons.items())
        program = _unified.compile(plan.edges, plan.code, -1, True, plan.roots,
                                   plan.graph, tests)
        plan = replace(plan, program=program)
    text_mask = 0
    if render:
        framing, parts = render
        literals = list(framing)
        keys = []
        code = bytearray()
        # Match the private output instructions in backend/output.h.
        ops = {'literal': 1, 'decimal': 2, 'escape': 6, 'noquote': 7}
        for op, operand in parts:
            if op != 'decimal':
                pool = literals if op == 'literal' else keys
                if operand not in pool:
                    pool.append(operand)
                operand = pool.index(operand)
            code.extend((ops[op], operand))
        spec = tuple(literals), tuple(keys), bytes(code)
        headers = tuple(path[0] for path in plan.paths)
        mode = 2 if destination == 'html-utf8' else 1

        if source == 'csv':
            def render_csv(doc):
                if _EXCEL is None or csv.get_dialect('excel') is not _EXCEL:
                    return NotImplemented
                return _unified._csv_output(plan.program, doc, headers,
                                            csv.field_size_limit(), spec, mode)
            return render_csv
        if source not in ('xml', 'json'):
            raise ValueError('unsupported render source')
        text_mask = sum(1 << i for i, key in enumerate(keys) if key in attributes)
        spec = mode, spec
    elif destination == 'sum':
        spec = None
    else:
        code = bytes(b for _, slot in projection.columns for b in (INTEGER_RESULT, slot))
        spec = (), code, -1 if destination == 'list' else -2, 0
    if source == 'dict':
        def read(rows):
            return _unified.records(plan.program, rows, spec)
    elif source == 'xml':
        mask = sum(1 << i for i, (key,) in enumerate(plan.paths) if key in attributes)

        def read(doc):
            target = _unified.target(plan.program, 'row', mask, spec, text_mask)
            parser = _xml.XMLParser(target=target)
            parser._select_text(_unified.TEXT, True)
            parser._select_events(_unified.EVENTS)
            return ET.fromstring(doc, parser=parser)
    elif spec is None:
        read = getattr(plan, source)().native
    elif source == 'json':
        read = decoder_for(plan.program, _emit=spec).decode
    elif source == 'csv':
        headers = tuple(path[0] for path in plan.paths)

        def read(doc):
            return _unified._csv_matrix(plan.program, doc, headers,
                                        csv.field_size_limit(), spec)
    else:
        raise ValueError('unknown source')
    return Binding(projection, source, destination, read).native
