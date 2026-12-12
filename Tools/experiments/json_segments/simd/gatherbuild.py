import sysconfig,subprocess as sp,sys
from pathlib import Path
s=Path('bytesplan.c').read_text()
key='static PyMethodDef speedups_methods[] = {'
assert s.count(key)==1
Path('gather.c').write_text(s.replace(key,'#include "gather.h"\n'+key+'\n    {"try_gather",try_gather,METH_O,NULL},'))
inc=sysconfig.get_path('include')
args=['gcc','-O3','-fPIC','-I'+inc,'-I'+inc+'/internal','-DDEFER_FLOAT=1','-DARRAY_RUNS=1','-DVECTOR_MIN=16']
if '--sanitize' in sys.argv:args+=['-O1','-g','-fsanitize=address,undefined','-fno-sanitize-recover=all']
sp.run([*args,'-shared','gather.c','emit8.o','regpack.o','-o','gather.so'],check=True)
