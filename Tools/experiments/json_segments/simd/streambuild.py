import sysconfig,subprocess as sp,sys
from pathlib import Path
s=Path('bytesplan.c').read_text()
key='static PyMethodDef speedups_methods[] = {'
assert s.count(key)==1
Path('streamvec.c').write_text(s.replace(key,'#include "streamvec.h"\n'+key+'\n    {"try_stream",try_stream,METH_VARARGS,NULL},'))
inc=sysconfig.get_path('include')
args=['gcc','-O3','-fPIC','-I'+inc,'-I'+inc+'/internal','-DDEFER_FLOAT=1','-DARRAY_RUNS=1','-DVECTOR_MIN=16']
if '--sanitize' in sys.argv:args+=['-O1','-g','-fsanitize=address,undefined','-fno-sanitize-recover=all']
if '--source-only' not in sys.argv:
    sp.run([*args,'-shared','streamvec.c','emit8.o','regpack.o','-o','streamvec.so'],check=True)
