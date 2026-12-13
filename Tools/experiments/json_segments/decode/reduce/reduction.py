"""Opt-in reduction of a JSON array of records, using the native scanner."""
from functools import partial
import json


def _compile_scan(left, right):
    if type(left) is not str or type(right) is not str:
        raise TypeError("expected two exact string field names")
    decoder = json.JSONDecoder()
    decoder.scan_once = partial(decoder.scan_once, _fields=frozenset((left, right)),
                                _sum_products=(left, right))
    return decoder.decode


def compile_sum_products(left, right):
    """Compile sum(r[left] * r[right] for r in json.loads(text)) for str input."""
    scan = _compile_scan(left, right)
    project = json.JSONDecoder()
    project.scan_once = partial(project.scan_once, _fields=frozenset((left, right)))

    def reduce_document(text):
        if type(text) is str and not text.startswith('\ufeff'):
            try:
                result = scan(text)
            except NotImplementedError:
                # A failed record guard restarts projection on the root array.
                result = NotImplemented
            if result is NotImplemented and text.lstrip(" \t\r\n").startswith("["):
                return sum(row[left] * row[right] for row in project.decode(text))
            if result is not NotImplemented:
                return result
        return sum(row[left] * row[right] for row in json.loads(text))

    return reduce_document
