import reservationbuild as b
from pathlib import Path
s=Path('scalar.c').read_text()
key='static PyObject *\nencoder_call(PyObject *op, PyObject *args, PyObject *kwds)\n{'
assert s.count(key)==1
s=s.replace(key,Path('nestedplan.h').read_text()+'\n'+key)
key='    JSONWriter state = {\n        .tail = PyUnicodeWriter_Create(0),'
assert s.count(key)==1
s=s.replace(key,'''    if ((PyDict_CheckExact(obj) || PyList_CheckExact(obj) || PyTuple_CheckExact(obj)) &&
        self->indent == Py_None && self->fast_encode && !self->sort_keys &&
        (self->markers == Py_None || (PyDict_CheckExact(self->markers) &&
                                      PyDict_GET_SIZE(self->markers)==0)) &&
        PyUnicode_CheckExact(self->item_separator) && PyUnicode_IS_ASCII(self->item_separator) &&
        PyUnicode_CheckExact(self->key_separator) && PyUnicode_IS_ASCII(self->key_separator)) {
        PyObject *text = nested_plan(self,obj);
        if (text) {
            PyObject *packed = PyTuple_Pack(1,text);
            Py_DECREF(text);
            return packed;
        }
        if (PyErr_Occurred()) return NULL;
    }
'''+key)
b.src=s[s.index('#define PREFLIGHT'):]
b.build('nested',128,32,0)
