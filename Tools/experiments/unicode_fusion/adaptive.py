"""Opt-in producer adapters. Only complete strings or bytes escape."""
import html
from _assembly import assemble, singleton
from fusion import PrettyPrinter, _format, guarded


def pretty(self, obj, context, maxlevels, level):
    if type(obj) is dict:
        if not obj:
            return '{}', True, False
        if (len(obj) == 1 and type(self) is PrettyPrinter and
                PrettyPrinter.format is _format and 'format' not in vars(self)
                and type(context) is dict and not context and maxlevels is None
                and type(level) is int and self._underscore_numbers is False
                and type(self._sort_dicts) is bool):
            result = singleton(obj)
            if result is not None:
                return result
    return guarded(self, obj, context, maxlevels, level)


def reference(source, table=False, utf8=False):
    if table:
        rows = [f"<tr><td>{i}</td><td>{html.escape(value)}</td></tr>"
                for i, value in source]
        text = '<table>' + ''.join(rows) + '</table>'
    else:
        text = ''.join(item[1:-1] for item in source)
    return text.encode() if utf8 else text


def render(source, table=False, utf8=False, *, adaptive=True):
    result = assemble(source, table, utf8, adaptive)
    if result is None:
        return reference(source, table, utf8)
    return result
