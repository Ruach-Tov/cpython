"""Build an in-memory variant of pinned tabulate 0.9.0 for the experiment."""
import hashlib
from pathlib import Path
from textwrap import indent
from types import ModuleType
import tabulate
from _properties import excludes


def variant(enabled=True):
    path = Path(tabulate.__file__)
    src = path.read_bytes()
    if hashlib.sha256(src).hexdigest() != '5f7af0a28fcd713b830c97388675945fa8c4950b05b58f8d187c900a5752d57d':
        raise ValueError('Use the pinned tabulate source')
    src = src.decode()
    original = src
    a = src.index('    plain_text = ')
    b = src.index('    enable_widechars =', a)
    # Both consumers return false for an empty string. Keep the original
    # tablefmt checks and the original conversion on any inconclusive proof.
    src = src[:a] + r'''    if _excludes("\x1b\r\n", "\t", headers, list_of_lists):
        plain_text = ""
        has_invisible = False
    else:
''' + indent(src[a:b], '    ') + src[b:]
    m = ModuleType('tabulate_proof')
    m.__file__ = str(path)
    m._excludes = excludes
    exec(compile(src if enabled else original, str(path)+'-proof', 'exec'), vars(m))
    return m
