"""Opt-in pprint experiment for CPython 3.12. No changes to public types."""
import io
from pprint import PrettyPrinter, _builtin_scalars, _recursion, _safe_tuple

_stock = PrettyPrinter._safe_repr
_format = PrettyPrinter.format
_plain = _builtin_scalars | {int, list, tuple, dict}


def _emit(self, obj, context, depth, level, write):
    """Send nested output to one sink. Return only the representation flags."""
    typ = type(obj)
    if typ in _builtin_scalars:
        write(repr(obj))
        return True, False
    if typ is int:
        write(f"{obj:_d}" if self._underscore_numbers else repr(obj))
        return True, False
    if typ is dict:
        left, right = '{', '}'
    elif typ is list:
        left, right = '[', ']'
    elif typ is tuple:
        left, right = '(', ',)' if len(obj) == 1 else ')'
    else:
        text, readable, recursive = _stock(self, obj, context, depth, level)
        write(text)
        return readable, recursive

    if not obj:
        write(left + right)
        return True, False
    ident = id(obj)
    if depth and level >= depth:
        write(left + '...' + right)
        return False, ident in context
    if ident in context:
        write(_recursion(obj))
        return False, True
    context[ident] = 1
    readable, recursive = True, False
    level += 1
    write(left)
    separator = ''
    if typ is dict:
        items = sorted(obj.items(), key=_safe_tuple) if self._sort_dicts else obj.items()
        for key, value in items:
            if separator:
                write(separator)
            separator = ', '
            # %s can invoke __str__ on a subclass returned by __repr__.
            # Preserve its position after both repr calls for custom objects.
            if type(key) not in _plain or type(value) not in _plain:
                k, kr, kc = self.format(key, context, depth, level)
                v, vr, vc = self.format(value, context, depth, level)
                write("%s: %s" % (k, v))
                readable = readable and kr and vr
                recursive = recursive or kc or vc
                continue
            kr, kc = _emit(self, key, context, depth, level, write)
            write(': ')
            vr, vc = _emit(self, value, context, depth, level, write)
            readable = readable and kr and vr
            recursive = recursive or kc or vc
    else:
        for item in obj:
            if separator:
                write(separator)
            separator = ', '
            ok, cycle = _emit(self, item, context, depth, level, write)
            if not ok:
                readable = False
            if cycle:
                recursive = True
    del context[ident]
    write(right)
    return readable, recursive


def variant(mode):
    if mode == 'stock':
        return _stock
    if mode not in ('join', 'writer'):
        raise ValueError(mode)

    def render(self, obj, context, maxlevels, level):
        if (type(self) is not PrettyPrinter or type(obj) not in (list, tuple, dict)
                or PrettyPrinter.format is not _format or 'format' in vars(self)
                or not obj):
            return _stock(self, obj, context, maxlevels, level)
        if mode == 'writer':
            sink = io.StringIO()
            flags = _emit(self, obj, context, maxlevels, level, sink.write)
            return sink.getvalue(), *flags
        pieces = []
        flags = _emit(self, obj, context, maxlevels, level, pieces.append)
        return ''.join(pieces), *flags

    return render

# Measure dispatch separately. Empty built-ins have a context-independent repr.
_writer = variant('writer')

def guarded(self, obj, context, maxlevels, level):
    typ = type(obj)
    if typ is dict and not obj:
        return '{}', True, False
    if typ is list and not obj:
        return '[]', True, False
    if typ is tuple and not obj:
        return '()', True, False
    if typ is dict and len(obj) == 1:
        return _stock(self, obj, context, maxlevels, level)
    return _writer(self, obj, context, maxlevels, level)
