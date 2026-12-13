"""Opt-in record projection for the experimental C scanner."""
from functools import partial
from json import JSONDecoder


def compile_projection(fields, **options):
    """Return a reusable decoder for str documents with selected record keys."""
    fields = tuple(fields)
    if any(type(k) is not str for k in fields):
        raise TypeError("field names must be exact strings")
    decoder = JSONDecoder(**options)
    decoder.scan_once = partial(decoder.scan_once, _fields=frozenset(fields))
    return decoder.decode
