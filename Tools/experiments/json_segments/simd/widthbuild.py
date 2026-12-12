"""Build the vector sizing experiment on the scalar C checkpoint."""
import subprocess as sp,sysconfig,sys
from pathlib import Path
inc=sysconfig.get_path('include')
flags=['-O3','-fPIC','-I'+inc,'-I'+inc+'/internal']
if '--sanitize' in sys.argv:
    flags+=['-O1','-g','-fsanitize=address,undefined','-fno-sanitize-recover=all']
if '--source-only' not in sys.argv:
    sp.run(['gcc',*flags,'-c','vectorwidth.c'],check=True)
if '--source-only' not in sys.argv:
    sp.run(['gcc',*flags,'-shared','-o','vecprobe.so','vectorwidth.o'],check=True)
s=Path('numericrun.h').read_text()
key='    int len = 0;'
assert s.count(key)==1
s=s.replace(key,'''    if (op == RUN_FLOAT && n >= VECTOR_MIN) {
        extern uint64_t object_widths(PyObject **,Py_ssize_t);
        if ((uint64_t)n > PY_SSIZE_T_MAX/32) return 0;
        return np_add(p,(Py_ssize_t)object_widths(items,n));
    }
'''+key)
Path('vecrun.h').write_text(s)
for stem,name in [('numeric','vecfloat'),('emptyfast','bothfast')]:
    s=Path(stem+'.c').read_text()
    assert s.count('#include "numericrun.h"')==1
    Path(name+'.c').write_text(s.replace('"numericrun.h"','"vecrun.h"'))
    if '--source-only' not in sys.argv:
        sp.run(['gcc',*flags,'-DDEFER_FLOAT=1','-DARRAY_RUNS=1','-DVECTOR_MIN=16',
            '-shared',name+'.c','vectorwidth.o','regpack.o','-o',name+'.so'],check=True)
