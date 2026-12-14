"""Bind a Weave projection to a native, row-major float matrix."""
from array import array
import csv
from functools import partial
import io
import json
from precision import convert, fused, integer, parameters, RealToken
import _json
import _unified

from transduce import project
from unified import _EXCEL

FLOAT_FIELD, INTEGER_RESULT = 6, 7


class Matrix:
    """Round directly to the destination type, then optionally apply one FMA."""

    def __init__(self, projection, source='csv', dtype='float64', *, missing='raise', affine=None):
        if dtype not in ('float32', 'float64') or missing not in ('raise', 'nan'):
            raise ValueError('expected float32 or float64 and missing=raise or nan')
        self.projection = projection
        self.source = source
        self.dtype = dtype
        self.width = len(projection.names)
        self.item = 4 if dtype == 'float32' else 8
        self.nan = missing == 'nan'
        self.keys = tuple(path[0] for path in projection.plan.paths)
        code = bytes(b for field, slot in projection.columns
                     for b in (FLOAT_FIELD if field else INTEGER_RESULT, slot))
        self.params = parameters(projection.names, affine, self.item)
        self.spec = projection.text, code, self.item, int(self.nan), self.params
        program = projection.plan.program
        if source == 'csv':
            self.reader = getattr(_unified, '_csv_matrix', None) or _json._csv_matrix
        elif source == 'json':
            if not hasattr(_json, '_csv_matrix'):
                raise NotImplementedError('JSON requires the experimental CPython build')
            decoder = json.JSONDecoder()
            decoder.scan_once = partial(decoder.scan_once, _demand=program, _emit=self.spec)
            self.reader = decoder.decode
        else:
            raise ValueError('expected csv or json')

    def native(self, doc):
        if type(doc) is not str:
            raise TypeError('expected a complete str document')
        if self.source == 'csv':
            if _EXCEL is None or csv.get_dialect('excel') is not _EXCEL:
                return NotImplemented
            try:
                return self.reader(self.projection.plan.program, doc, self.keys,
                                   csv.field_size_limit(), self.spec)
            except UnicodeEncodeError:
                return NotImplemented
        try:
            return self.reader(doc)
        except (NotImplementedError, RecursionError):
            return NotImplemented

    def reference(self, doc):
        p = self.projection
        plan = p.plan
        rows = (csv.DictReader(io.StringIO(doc, newline=''), dialect=_EXCEL)
                if self.source == 'csv' else json.loads(doc, parse_float=RealToken))
        result = array('f' if self.item == 4 else 'd')
        for row in rows:
            pc = plan.roots[0]
            while pc >= 2:
                pos = 3 * (pc-2)
                test = integer(row[self.keys[plan.graph[pos]]])
                pc = plan.graph[pos + 1 + bool(test)]
            if not pc:
                continue
            values = plan.evaluate([row], lambda r, path: integer(r[path[0]]))
            for (field, slot), pair in zip(p.columns, self.params):
                value = row[p.text[slot]] if field else values[slot]
                if self.nan and (value is None or value == ''):
                    value = float('nan')
                result.append(fused(convert(value, self.item), pair, self.item))
        return result

    def buffer(self, doc):
        data = self.native(doc)
        return self.reference(doc) if data is NotImplemented else data

    def view(self, data):
        import numpy as np
        return np.frombuffer(data, dtype=self.dtype).reshape(-1, self.width)

    def __call__(self, doc):
        return self.view(self.buffer(doc))
