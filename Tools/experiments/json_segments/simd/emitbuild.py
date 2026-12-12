from pathlib import Path
import subprocess as sp,sys,sysconfig
inc=sysconfig.get_path('include')
flags=['gcc','-O3','-fPIC','-I'+inc,'-I'+inc+'/internal','-DDEFER_FLOAT=1','-DARRAY_RUNS=1','-DVECTOR_MIN=16']
if '--sanitize' in sys.argv:
    flags+=['-O1','-g','-fsanitize=address,undefined','-fno-sanitize-recover=all']
s=Path('numericemit.h').read_text()
key='    Py_ssize_t previous = 0;'
assert s.count(key)==1
Path('emitrun.h').write_text(s.replace(key,'''    if (op==RUN_FLOAT && n>=VECTOR_MIN && p->kind==PyUnicode_1BYTE_KIND) {
        extern size_t emit_objects(PyObject **,Py_ssize_t,char *,const char *,size_t);
        PyObject *sep=p->enc->item_separator;
        p->pos+=emit_objects(items,n,(char *)p->data+p->pos,
                             (const char *)PyUnicode_1BYTE_DATA(sep),PyUnicode_GET_LENGTH(sep));
        return;
    }
'''+key))
s=Path('bothfast.c').read_text()
assert s.count('"numericemit.h"')==1
Path('realize.c').write_text(s.replace('"numericemit.h"','"emitrun.h"'))
sp.run([*flags,'-c','emit8.c'],check=True)
if '--source-only' in sys.argv: sys.exit(0)
sp.run([*flags,'-shared','realize.c','emit8.o','regpack.o','-o','realize.so'],check=True)
if '--sanitize' not in sys.argv:
    sp.run([*flags,'-shared','emitprobe.c','emit8.o','-o','emitprobe.so'],check=True)
