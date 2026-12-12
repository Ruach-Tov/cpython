"""Generate one-GIL-release control and larger single-buffer variant."""
from pathlib import Path
import sys, subprocess, sysconfig

s=Path('streamvec.h').read_text()
def edit(old,new):
    global s
    assert s.count(old)==1,old
    s=s.replace(old,new)

# Only raw C data may be accessed in the serialization loop.
edit('int fd, count;', 'int fd, count, error;\n    PyThreadState *saved;')
edit('        Py_BEGIN_ALLOW_THREADS','')
edit('        Py_END_ALLOW_THREADS','')
edit('if (PyErr_CheckSignals()<0) return 0;', '''PyEval_RestoreThread(w->saved);
            int raised=PyErr_CheckSignals();
            w->saved=PyEval_SaveThread();
            if (raised<0) return 0;''')
edit('errno=n==0 ? EIO : err;\n            PyErr_SetFromErrno(PyExc_OSError);',
     'w->error=n==0 ? EIO : err;')
edit('static VEC int stream_leaf(Stream *w,PyObject *s)\n{\n    Py_ssize_t n=PyUnicode_GET_LENGTH(s);','''
typedef struct {
    Py_ssize_t length;
    int kind, ascii;
    const uint8_t *data;
} Leaf;

static Leaf snapshot(PyObject *s)
{
    return (Leaf){PyUnicode_GET_LENGTH(s), PyUnicode_KIND(s),
                  PyUnicode_IS_ASCII(s), PyUnicode_DATA(s)};
}

static VEC int stream_leaf(Stream *w,Leaf leaf)
{
    Py_ssize_t n=leaf.length;''')
edit('PyUnicode_IS_ASCII(s) && n>=','leaf.ascii && n>=')
edit('const uint8_t *p=PyUnicode_1BYTE_DATA(s);','const uint8_t *p=leaf.data;')
edit('int kind=PyUnicode_KIND(s);\n        const uint8_t *p=PyUnicode_DATA(s);',
     'int kind=leaf.kind;\n        const uint8_t *p=leaf.data;')
edit('Stream w;', 'Stream w;\n    Leaf k[MAX_FIELDS],v[MAX_FIELDS];\n    w.saved=NULL; w.error=0;')
edit('Py_INCREF(keys[i]);','k[i]=snapshot(keys[i]);\n        v[i]=snapshot(vals[i]);\n        Py_INCREF(keys[i]);')
edit('    w.buf[w.used++]=\'{\';','    w.saved=PyEval_SaveThread();\n    w.buf[w.used++]=\'{\';')
for name in ('keys','vals'):
    edit('stream_leaf(&w,'+name+'[i])','stream_leaf(&w,'+name[0]+'[i])')
edit('done:\n    PyMem_Free', '''done:
    if (w.saved) PyEval_RestoreThread(w.saved);
    if (w.error) {
        errno=w.error;
        PyErr_SetFromErrno(PyExc_OSError);
    }
    PyMem_Free''')
s=s.replace('1048576','4194304')
Path('serialvec.h').write_text(s)
exec(Path('streambuild.py').read_text().replace('streamvec','serialvec'))
