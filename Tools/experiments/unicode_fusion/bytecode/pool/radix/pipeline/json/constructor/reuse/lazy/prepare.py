"""Factor the constructor prototype into speculative and general execution."""
from pathlib import Path

src = Path('ctor.c').read_text()
start = src.index('static PyObject *\nencoder_call(')
plan = src.index('    // Keep argument validation', start)
general = src.index('    JSONWriter state =', plan)
end = src.index('static PyObject *\n_encoded_const', general)
src = src[:start] + '''static PyObject *
try_plan(PyEncoderObject *self, PyObject *obj)
{
    PyObject *op = (PyObject *)self;
''' + src[plan:general] + '''    return NULL;
}

static PyObject *
encode_general(PyEncoderObject *self, PyObject *obj, Py_ssize_t indent_level)
{
''' + src[general:end] + src[start:plan] + '''    PyObject *out = try_plan(self, obj);
    if (out || PyErr_Occurred()) return out;
    return encode_general(self, obj, indent_level);
}

#include "prepared.h"

''' + src[end:]
slot = '    {Py_tp_call, encoder_call},'
assert src.count(slot)==1
Path('prepared.c').write_text(src.replace(slot,slot+'\n    {Py_tp_methods, prepared_methods},'))
p=Path('prepared.c')
s=p.read_text().replace('} PyEncoderObject;', '    unsigned int lazy_version;\n} PyEncoderObject;')
p.write_text(s)
