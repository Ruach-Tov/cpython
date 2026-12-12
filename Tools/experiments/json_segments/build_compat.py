"""Reproduce the Linux CPython 3.12.16 encoder-only benchmark builds.

Run in an empty scratch directory with paths to the original 3.12.16
Modules/_json.c, the fork baseline and the experimental source, in order.
The resulting extensions are local experiments, never install them.
"""
from pathlib import Path
import subprocess
import sys
import sysconfig

SHIM = r"""
#define PyEncoderObject_CAST(op) ((PyEncoderObject*)(op))
#define PyAnyDict_Check PyDict_Check
#define PyAnyDict_CheckExact PyDict_CheckExact
#define Py_BEGIN_CRITICAL_SECTION_SEQUENCE_FAST(x)
#define Py_END_CRITICAL_SECTION_SEQUENCE_FAST()
#define Py_BEGIN_CRITICAL_SECTION(x)
#define Py_END_CRITICAL_SECTION()
#define _Py_CRITICAL_SECTION_ASSERT_OBJECT_LOCKED(x)
#define _PyErr_FormatNote(...)
typedef _PyUnicodeWriter PyUnicodeWriter;
#define PyUnicodeWriter_WriteChar _PyUnicodeWriter_WriteChar
#define PyUnicodeWriter_WriteASCII _PyUnicodeWriter_WriteASCIIString
#define PyUnicodeWriter_WriteStr _PyUnicodeWriter_WriteStr
static PyUnicodeWriter *PyUnicodeWriter_Create(int unused){
 PyUnicodeWriter *w=PyMem_Malloc(sizeof(*w));if(!w){PyErr_NoMemory();return NULL;}
 _PyUnicodeWriter_Init(w);w->overallocate=1;return w;
}
static void PyUnicodeWriter_Discard(PyUnicodeWriter *w){_PyUnicodeWriter_Dealloc(w);PyMem_Free(w);}
static PyObject *PyUnicodeWriter_Finish(PyUnicodeWriter *w){PyObject *v=_PyUnicodeWriter_Finish(w);PyMem_Free(w);return v;}
static int PyUnicodeWriter_WriteRepr(PyUnicodeWriter *w,PyObject *v){
 PyObject *s=PyObject_Repr(v);if(!s)return -1;
 int r=_PyUnicodeWriter_WriteStr(w,s);Py_DECREF(s);return r;
}
"""


def adapt(base, source, modified):
    def section(start, end):
        pos = source.index(start)
        return source[pos:source.index(end, pos)]

    def old(first, last=None):
        return ''.join(base.splitlines(True)[first-1:last])

    out = old(1, 17) + SHIM
    if modified:
        out = ('#define PyUnstable_Object_IsUniquelyReferenced(x) '
               '(Py_REFCNT(x)==1)\n' + out)
        out += section('/* Keep small tokens', 'typedef struct _PyEncoderObject')
    out += old(18, 87).replace('PyCFunction fast_encode;',
                               section('int (*fast_encode)', '\n'))
    out += section('static int\nencoder_listencode_list',
                   'static void\nraise_errmsg(const char *msg, PyObject *s, Py_ssize_t end)\n{')
    out += old(305, 1252)
    out += section('    s->fast_encode = NULL;',
                   'static void\nencoder_dealloc(PyObject *self)\n{')
    return out + old(1699)


def build(name, code):
    inc = Path(sysconfig.get_path('include'))
    with open(name + '.c', 'x') as f:
        f.write(code)
    subprocess.run(['gcc', '-O3', '-shared', '-fPIC', '-I' + str(inc),
                    '-I' + str(inc / 'internal'), name + '.c',
                    '-o', name + '.so'], check=True)


if __name__ == '__main__':
    if sys.version_info[:3] != (3, 12, 16):
        raise SystemExit('This compatibility experiment requires 3.12.16')
    base, parent, branch = [Path(arg).read_text() for arg in sys.argv[1:]]
    # The existing writer and its deferred successor share the same shim.
    build('new312', adapt(base, parent, 'JSONWriter' in parent))
    modified = adapt(base, branch, True)
    build('final312', modified)
    # Two controls isolate the sizing changes and reuse of emitted spans.
    assert modified.count('writer->last_escape == pystr') == 2
    assert modified.count('last == part.text') == 1
    fused = modified.replace('writer->last_escape == pystr', '0')
    fused = fused.replace('last == part.text', '0')
    build('fusion', fused)
    assert fused.count('writer->seen_escape || writer->parts != NULL') == 2
    build('sizing', fused.replace('writer->seen_escape || writer->parts != NULL', '0'))
    # Export separate Unicode chunks only for the descriptor microbenchmark.
    # This shim materializes each escaped chunk, never the entire document.
    call = 'result = json_join_parts(writer);'
    assert modified.count(call) == 1
    chunks = r"""
        result = PyList_New(writer->used);
        if (result != NULL) {
            for (Py_ssize_t i = 0; i < writer->used; i++) {
                JSONPart part = writer->parts[i];
                PyObject *piece;
                if (!part.escaped_size) {
                    piece = Py_NewRef(part.text);
                }
                else {
                    piece = PyUnicode_New(part.escaped_size,
                        writer->ascii_only ? 127 : PyUnicode_MAX_CHAR_VALUE(part.text));
                    if (piece == NULL) {
                        Py_CLEAR(result);
                        break;
                    }
                    json_emit_escape(piece, 0, part.text, writer->ascii_only);
                }
                PyList_SET_ITEM(result, i, piece);
            }
        }"""
    build('fragments', modified.replace(call, chunks))
