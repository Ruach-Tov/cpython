"""Generate a bytes-only sibling of the existing recursive plan."""
import re,sys,sysconfig,subprocess as sp
from pathlib import Path
s=Path('realize.c').read_text()
a=s.index('// CPython 3.12 GIL-only experiment.')
b=s.index('static PyObject *\nnested_plan(',a)
body=s[a:b]
for h in ('vecrun.h','emitrun.h'):
    assert body.count(f'#include "{h}"')==1
    body=body.replace(f'#include "{h}"',Path(h).read_text())
a=body.index('            if (!p->w.ascii_only)')
b=body.index('            op = size ==',a)
body=body[:a]+'''            p->w.pending=0;
            if (PyUnicode_IS_ASCII(v))
                size=vsize(&p->w,PyUnicode_1BYTE_DATA(v),n,0);
            else {
                size=u8walk(PyUnicode_DATA(v),kind,n,NULL);
                if (size<0) return 0;
                size+=2;
            }
'''+body[b:]
a=body.index('        if (op) {',body.index('np_emit_leaf(Nested'))
b=body.index('    if (key) np_char',a)
body=body[:a]+'''        uint8_t *dst=p->data;
        Py_ssize_t n=PyUnicode_GET_LENGTH(v);
        dst[p->pos++]='"';
        if (!op && PyUnicode_IS_ASCII(v)) {
            memcpy(dst+p->pos,PyUnicode_DATA(v),n);
            p->pos+=n;
        }
        else if (PyUnicode_IS_ASCII(v)) {
            const uint64_t *saved=op==1 ? NULL : p->w.arena+(op-2);
            p->pos=replay(dst,p->pos,PyUnicode_1BYTE_DATA(v),n,u8actions,saved);
        }
        else p->pos+=u8walk(PyUnicode_DATA(v),PyUnicode_KIND(v),n,dst+p->pos);
        dst[p->pos++]='"';
        return;
    }
'''+body[b:]
# Keep the original str paths intact. Generate distinct names for the byte sink.
body=re.sub(r'\b(np_\w+|Nested|NPString)\b',r'u8_\1',body)
a=s.index('#if PY_BIG_ENDIAN\n#define PAIR')
b=s.index('#undef PAIR',a)+len('#undef PAIR')
table=s[a:b].replace('actions[512]','u8actions[512]')
extra='''
static PyObject *
try_utf8(PyObject *module, PyObject *v)
{
    PyEncoderObject enc={.allow_nan=1};
    enc.item_separator=PyUnicode_FromString(", ");
    if (!enc.item_separator) return NULL;
    enc.key_separator=PyUnicode_FromString(": ");
    if (!enc.key_separator) { Py_DECREF(enc.item_separator); return NULL; }
    u8_Nested p={.enc=&enc,.capacity=128,.kind=PyUnicode_1BYTE_KIND,.w={.plan_first=1}};
    p.ops=p.local;
    if (PyList_CheckExact(v) || PyTuple_CheckExact(v))
        p.root_run=numeric_kind(v,1);
    if (u8_np_visit(&p,v,0)) {
        p.out=PyBytes_FromStringAndSize(NULL,p.total);
        if (p.out) {
            p.data=PyBytes_AS_STRING(p.out);
            u8_np_emit(&p,v);
            if (p.pos!=p.total || p.index!=p.count || p.cursor!=p.used) {
                Py_CLEAR(p.out);
                PyErr_SetString(PyExc_SystemError,"inconsistent UTF-8 plan");
            }
        }
    }
    if (p.ops!=p.local) PyMem_Free(p.ops);
    PyMem_Free(p.numbers);
    PyMem_Free(p.w.arena);
    Py_DECREF(enc.item_separator);
    Py_DECREF(enc.key_separator);
    if (!p.out && !PyErr_Occurred()) Py_RETURN_NONE;
    return p.out;
}
'''
key='static PyMethodDef speedups_methods[] = {'
assert s.count(key)==1
s=s.replace(key,'#include "utf8leaf.h"\n'+table+'\n'+body+extra+key+'\n    {"try_utf8", try_utf8, METH_O, NULL},')
Path('bytesplan.c').write_text(s)
inc=sysconfig.get_path('include')
flags=['gcc','-O3','-fPIC','-I'+inc,'-I'+inc+'/internal','-DDEFER_FLOAT=1','-DARRAY_RUNS=1','-DVECTOR_MIN=16']
if '--sanitize' in sys.argv:
    flags+=['-O1','-g','-fsanitize=address,undefined','-fno-sanitize-recover=all']
if '--source-only' not in sys.argv:
    sp.run([*flags,'-shared','bytesplan.c','emit8.o','regpack.o','-o','bytesplan.so'],check=True)
