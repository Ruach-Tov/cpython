"""Opt-in specializer for a reviewed Plotille version, imported before application edits."""
from hashlib import sha256
from pathlib import Path
import sys
import builtins
from plotille import _canvas, _colors, _dots
from _glyphs import emit

for mod, fingerprint in (
    (_canvas, '195941c825c76695ba89054b8f4c9232d5643498c9fba70c0d8f15238a98667d'),
    (_dots, '6a7dd240595e7c00454f7b9e0866112f8875bbab84fe717a34177ba706837f88'),
    (_colors, 'eaa3e0cdc627a21f02a50979abe2ddd186815481c3ab29a07d8c26e3c4e453af'),
):
    if sha256(Path(mod.__file__).read_bytes()).hexdigest() != fingerprint:
        raise RuntimeError('unreviewed Plotille source')

Canvas, Dots = _canvas.Canvas, _dots.Dots
original = Canvas.plot
color = _dots.color
convert = Dots.__str__
marker, kwargs = Dots.marker, Dots.color_kwargs
base = (object,)
codes = (convert.__code__, color.__code__, marker.fget.__code__, kwargs.fget.__code__)
# Live mapping proxies. A later class edit remains visible.
dot_vars, canvas_vars = vars(Dots), vars(Canvas)
cg, dg = vars(_canvas), vars(_dots)
standard = (builtins.chr, builtins.str, builtins.map, builtins.reversed)


def eligible(canvas):
    d = dot_vars
    return (type(canvas) is Canvas and Canvas.__getattribute__ is object.__getattribute__
            and '_canvas' not in canvas_vars and '__getattr__' not in canvas_vars
            and Canvas.__bases__ == base and Dots.__bases__ == base
            and Dots.__getattribute__ is object.__getattribute__
            and d.get('__str__') is convert and d.get('marker') is marker
            and d.get('color_kwargs') is kwargs and _dots.color is color
            and '_marker' not in d and '_dots' not in d and 'fg' not in d
            and 'bg' not in d and '_color_kwargs' not in d
            and convert.__code__ is codes[0] and color.__code__ is codes[1]
            and marker.fget.__code__ is codes[2] and kwargs.fget.__code__ is codes[3]
            and 'chr' not in dg and builtins.chr is standard[0]
            and builtins.str is standard[1] and builtins.map is standard[2]
            and builtins.reversed is standard[3]
            and 'str' not in cg and 'map' not in cg and 'reversed' not in cg
            and sys.gettrace() is None and sys.getprofile() is None)


def specialize(runs=False):
    def plot(self, linesep=original.__defaults__[0]):
        if eligible(self):
            result = emit(self._canvas, linesep, Dots, runs)
            if result is not None:
                return result
        return original(self, linesep)
    return plot
