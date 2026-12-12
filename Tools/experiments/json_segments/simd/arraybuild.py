import reservationbuild as b
from pathlib import Path
s=Path('memo.c').read_text()
key='static PyObject *\nencoder_call(PyObject *op, PyObject *args, PyObject *kwds)\n{'
assert s.count(key)==1
s=s.replace(key,Path('arrayplan.h').read_text()+'\n'+key)
key='    JSONWriter state = {\n        .tail = PyUnicodeWriter_Create(0),'
assert s.count(key)==1
s=s.replace(key,'''    if ((PyList_CheckExact(obj) || PyTuple_CheckExact(obj)) &&
        self->indent == Py_None && self->fast_encode &&
        (self->markers == Py_None || (PyDict_CheckExact(self->markers) &&
                                      PyDict_GET_SIZE(self->markers)==0)) &&
        PyUnicode_CheckExact(self->item_separator) &&
        PyUnicode_IS_ASCII(self->item_separator)) {
        PyObject *text;
        Py_BEGIN_CRITICAL_SECTION_SEQUENCE_FAST(obj);
        text = plan_array(obj, self->item_separator,
                          self->fast_encode == write_escaped_ascii);
        Py_END_CRITICAL_SECTION_SEQUENCE_FAST();
        if (text) {
            PyObject *packed = PyTuple_Pack(1, text);
            Py_DECREF(text);
            return packed;
        }
        if (PyErr_Occurred()) return NULL;
    }
'''+key)
# Reuse the compiler helper without repeating the runtime globals.
for k,name in enumerate(['fusedarray','checkedarray']):
 b.src='#define PREFLIGHT %d\n'%k+s[s.index('#define LEVEL'):]
 b.build(name,128,32,0)
