/* Independent client compiled twice against unmodified 3.12 headers. */
#include <Python.h>

static PyObject *
read_text(PyObject *module, PyObject *text)
{
    if (!PyUnicode_CheckExact(text)) {
        PyErr_SetString(PyExc_TypeError, "expected exact str");
        return NULL;
    }
#ifdef Py_LIMITED_API
    Py_ssize_t size;
    const char *utf8 = PyUnicode_AsUTF8AndSize(text, &size);
    if (!utf8) {
        return NULL;
    }
    return PyUnicode_DecodeUTF8(utf8, size, "strict");
#else
    return PyUnicode_FromKindAndData(PyUnicode_KIND(text),
                                     PyUnicode_DATA(text),
                                     PyUnicode_GET_LENGTH(text));
#endif
}
static PyMethodDef methods[] = {
    {"read", read_text, METH_O, NULL},
    {NULL, NULL, 0, NULL}
};
#ifdef Py_LIMITED_API
static struct PyModuleDef def = {PyModuleDef_HEAD_INIT, "stable", NULL, -1, methods};
PyMODINIT_FUNC PyInit_stable(void) { return PyModule_Create(&def); }
#else
static struct PyModuleDef def = {PyModuleDef_HEAD_INIT, "direct", NULL, -1, methods};
PyMODINIT_FUNC PyInit_direct(void) { return PyModule_Create(&def); }
#endif
