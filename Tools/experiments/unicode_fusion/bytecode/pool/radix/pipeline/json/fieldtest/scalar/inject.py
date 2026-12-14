from pathlib import Path
import sys
p=Path(sys.argv[1])
s=p.read_text()
needle='static PyObject *\ntry_plan(PyEncoderObject *self, PyObject *obj)\n{'
assert s.count(needle)==1
p.write_text(s.replace(needle,Path('scalar.h').read_text()+'\n'+needle+'''
    if (self->indent == Py_None &&
        (obj == Py_None || PyBool_Check(obj) ||
         PyLong_CheckExact(obj) || PyFloat_CheckExact(obj))) {
        return scalar_root(self, obj);
    }'''))

# Restore this interpreter's argument validation, signatures and help
# text for both string functions. Retain the Weave escape kernels.
clinic=(p.parent/'clinic/_json.c.h').read_text()
wrappers=clinic[clinic.index('PyDoc_STRVAR(py_encode_basestring_ascii__doc__'):
                clinic.index('static PyObject *\nencoder_new_impl(')]
s=p.read_text()
a=s.index('PyDoc_STRVAR(pydoc_encode_basestring_ascii,')
b=s.index('static void\nscanner_dealloc',a)
s=s[:a]+'#include "pycore_modsupport.h"\n'+wrappers+'''static PyObject *
py_encode_basestring_ascii_impl(PyObject *module, PyObject *pystr)
{
    return ascii_escape_unicode(pystr);
}

static PyObject *
py_encode_basestring_impl(PyObject *module, PyObject *pystr)
{
    return escape_unicode(pystr);
}

'''+s[b:]
a=s.rindex('    {"encode_basestring_ascii",')
b=s.index('    {NULL, NULL, 0, NULL}',a)
s=s[:a]+'''    PY_ENCODE_BASESTRING_ASCII_METHODDEF
    PY_ENCODE_BASESTRING_METHODDEF
'''+s[b:]
p.write_text(s)
