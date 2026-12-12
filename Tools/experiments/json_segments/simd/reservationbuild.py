from pathlib import Path
import sys, subprocess,sysconfig
src=Path('hy2.c').read_text()
key='    int seen_escape;'
assert src.count(key)==1
src=src.replace(key,key+'\n    int plan_first;')
src=src.replace('(w->seen_escape || w->parts)','(w->seen_escape || w->parts || w->plan_first)')
key='    writer->pending=0;\n    if (writer->last_escape == pystr)'
assert src.count(key)==2
src=src.replace(key,'''    writer->plan_first = (input_chars >= FIRST_MIN && PyUnicode_CheckExact(pystr)
                          && (ALL_WIDTHS || kind == PyUnicode_1BYTE_KIND));
'''+key)
src=src.replace('if (writer->seen_escape || writer->parts != NULL)', 'if (writer->plan_first || writer->seen_escape || writer->parts != NULL)')
direct=r'''
static PyObject *
one_byte_result(PyObject *source, int ascii_only)
{
    JSONWriter state = {.plan_first=1, .ascii_only=ascii_only};
    Py_ssize_t n = PyUnicode_GET_LENGTH(source);
    Py_ssize_t size = vsize(&state, PyUnicode_DATA(source), n, ascii_only);
    PyObject *out = PyUnicode_New(size, ascii_only ? 127 : PyUnicode_MAX_CHAR_VALUE(source));
    if (out != NULL) {
        if (size == n + 2) {
            Py_UCS1 *dst = PyUnicode_1BYTE_DATA(out);
            dst[0] = dst[n+1] = '"';
            memcpy(dst+1, PyUnicode_DATA(source), n);
        } else {
            Py_ssize_t end = json_emit_escape(out,0,source,ascii_only,
                                              state.pending ? state.arena : NULL);
            assert(end == size);
            (void)end;
        }
    }
    PyMem_Free(state.arena);
    return out;
}
'''
key='static PyObject *\nascii_escape_unicode(PyObject *pystr)\n{'
assert src.count(key)==1
src=src.replace(key,direct+key)
for name,mode in [('ascii_escape_unicode',1),('escape_unicode',0)]:
 key='static PyObject *\n'+name+'(PyObject *pystr)\n{'
 assert src.count(key)==1
 src=src.replace(key,key+'''
    if (PyUnicode_KIND(pystr)==PyUnicode_1BYTE_KIND &&
        PyUnicode_GET_LENGTH(pystr)>=BARE_MIN &&
        PyUnicode_GET_LENGTH(pystr)<=(PY_SSIZE_T_MAX-2)/6)
        return one_byte_result(pystr, '''+str(mode)+''');''')
def build(name,first='first_limit',bare='bare_limit',wide='all_widths'):
 head=f'''#include <stdint.h>
intptr_t first_limit=INTPTR_MAX, bare_limit=INTPTR_MAX, all_widths=0;
#define FIRST_MIN {first}
#define BARE_MIN {bare}
#define ALL_WIDTHS {wide}
'''
 Path(name+'.c').write_text(head+src)
 if '--source-only' in sys.argv: return
 inc=sysconfig.get_path('include')
 subprocess.run(['gcc','-O3','-shared','-fPIC','-I'+inc,'-I'+inc+'/internal',name+'.c','regpack.o','-o',name+'.so'],check=True)
if __name__=='__main__':
 build('firstsweep')
