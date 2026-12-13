/* Length of strip/lstrip/rstrip on exact Unicode. Private CPython 3.16. */
#define Py_BUILD_CORE_MODULE
#include <Python.h>
#include "pycore_interp.h"

enum { LEFT=1, RIGHT=2, BOTH=3 };

static PyObject *
query(PyObject *context, PyObject *const *args, Py_ssize_t nargs)
{
    if (nargs != 2 && nargs != 3) {
        PyErr_SetString(PyExc_TypeError, "expected length callable, receiver and optional character");
        return NULL;
    }
    PyObject *length = args[0], *s = args[1];
    PyObject *chars = nargs == 3 ? args[2] : Py_None;
    if (length != PyTuple_GET_ITEM(context, 0) || !PyUnicode_CheckExact(s) ||
        (chars != Py_None && (!PyUnicode_CheckExact(chars) || PyUnicode_GET_LENGTH(chars) != 1))) {
        PyObject *name = PyTuple_GET_ITEM(context, 1);
        PyObject *value = nargs == 2 ? PyObject_CallMethodNoArgs(s, name)
                                      : PyObject_CallMethodOneArg(s, name, chars);
        if (!value) {
            return NULL;
        }
        PyObject *result = PyObject_CallOneArg(length, value);
        Py_DECREF(value);
        return result;
    }
    int op = (int)PyLong_AsLong(PyTuple_GET_ITEM(context, 2));
    int kind = PyUnicode_KIND(s);
    const void *data = PyUnicode_DATA(s);
    Py_ssize_t lo = 0, hi = PyUnicode_GET_LENGTH(s);
    if (chars != Py_None) {
        Py_UCS4 ch = PyUnicode_READ_CHAR(chars, 0);
        if (op & LEFT) {
            while (lo < hi && PyUnicode_READ(kind, data, lo) == ch) {
                lo++;
            }
        }
        if (op & RIGHT) {
            while (hi > lo && PyUnicode_READ(kind, data, hi-1) == ch) {
                hi--;
            }
        }
    }
    else {
        if (op & LEFT) {
            while (lo < hi && Py_UNICODE_ISSPACE(PyUnicode_READ(kind, data, lo))) {
                lo++;
            }
        }
        if (op & RIGHT) {
            while (hi > lo && Py_UNICODE_ISSPACE(PyUnicode_READ(kind, data, hi-1))) {
                hi--;
            }
        }
    }
    return PyLong_FromSsize_t(hi-lo);
}

static PyMethodDef operations[] = {
    {"lstrip", _PyCFunction_CAST(query), METH_FASTCALL, NULL},
    {"rstrip", _PyCFunction_CAST(query), METH_FASTCALL, NULL},
    {"strip", _PyCFunction_CAST(query), METH_FASTCALL, NULL}
};

static int
setup(PyObject *module)
{
    PyObject *length = PyDict_GetItemString(PyInterpreterState_Get()->builtins_copy, "len");
    if (!length) {
        PyErr_SetString(PyExc_RuntimeError, "missing original len");
        return -1;
    }
    for (int i = LEFT; i <= BOTH; i++) {
        PyMethodDef *def = &operations[i-1];
        PyObject *ctx = Py_BuildValue("(Osi)", length, def->ml_name, i);
        if (!ctx) {
            return -1;
        }
        PyObject *fn = PyCFunction_New(def, ctx);
        Py_DECREF(ctx);
        if (!fn || PyModule_Add(module, def->ml_name, fn) < 0) {
            return -1;
        }
    }
    return 0;
}

static PyModuleDef_Slot slots[] = {{Py_mod_exec, setup}, {0, NULL}};
static struct PyModuleDef module = {
    PyModuleDef_HEAD_INIT, "_boundary", NULL, 0, NULL, slots
};
PyMODINIT_FUNC
PyInit__boundary(void)
{
    return PyModuleDef_Init(&module);
}
