"""GCC-specific diagnostics. Keep the production headers unchanged."""
from pathlib import Path
exec(Path('splitbuild.py').read_text().split('base=Path(')[0])
compile_unit('firstvec','budget','--param=inline-unit-growth=80')
link('budget','budget')
key='#include "Python.h"'
src=Path('firstvec.c').read_text()
assert src.count(key)==1
Path('forcewrite.c').write_text(src.replace(key,key+'''
static inline __attribute__((always_inline)) void
(PyUnicode_WRITE)(int, void *, Py_ssize_t, Py_UCS4);
'''))
compile_unit('forcewrite','forcewrite')
link('forcewrite','forcewrite')
