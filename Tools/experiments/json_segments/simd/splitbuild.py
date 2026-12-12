"""Separate the v4 sinks from the v3 str encoder without changing its algorithms."""
from pathlib import Path
import subprocess as sp, sysconfig, sys

inc=sysconfig.get_path('include')
flags=['gcc','-O3','-fPIC','-I'+inc,'-I'+inc+'/internal',
       '-DDEFER_FLOAT=1','-DARRAY_RUNS=1','-DVECTOR_MIN=16']
if '--sanitize' in sys.argv:
    flags+=['-O1','-g','-fsanitize=address,undefined','-fno-sanitize-recover=all']
def compile_unit(src,name,*extra):
    Path(name+".inline").write_text("")  # GCC appends optimization remarks.
    sp.run([*flags,*extra,'-fopt-info-inline-all='+name+'.inline','-c',src+'.c','-o',name+'.o'],check=True)
def link(name,*objs):
    sp.run([*flags,'-shared',*[obj+'.o' for obj in objs],'emit8.o','regpack.o','-o',name+'.so'],check=True)

base=Path('realize.c').read_text()
full=Path('firstvec.c').read_text()
marker='static PyMethodDef speedups_methods[] = {'
assert base.count(marker)==full.count(marker)==1
prefix,methods=full.split(marker)
assert methods.splitlines()[3:]==base.split(marker)[1].splitlines()[1:]
decl='''__attribute__((visibility("hidden"))) PyObject *try_utf8(PyObject *,PyObject *);
__attribute__((visibility("hidden"))) PyObject *try_stream(PyObject *,PyObject *);
'''
Path('splitcore.c').write_text(base.split(marker)[0]+decl+marker+methods)
# Reuse shared static helpers. GCC removes unused static definitions.
prefix=prefix.replace('#include "firstvec.h"',Path('firstvec.h').read_text())
for name in ('try_utf8','try_stream'):
    for gap in ('','\n'):
        prefix=prefix.replace('static PyObject *'+gap+name+'(', '__attribute__((visibility("hidden"))) PyObject *'+name+'(')
prefix=prefix.replace('intptr_t first_limit=INTPTR_MAX, bare_limit=INTPTR_MAX, all_widths=0;',
                      'extern intptr_t first_limit, bare_limit, all_widths;')
for var in ('size_min','escape_min'):
    prefix=prefix.replace('intptr_t '+var+' = 0;', 'extern intptr_t '+var+';')
Path('splitsinks.c').write_text(prefix)
compile_unit('splitcore','splitcore')
compile_unit('splitsinks','splitsinks')
link('split','splitcore','splitsinks')
if '--default' not in sys.argv:
    link('reverse','splitsinks','splitcore')
if '--controls' in sys.argv:
    for src in ('realize','firstvec'):
        compile_unit(src,'matched'+src)
        link('matched'+src,'matched'+src)
