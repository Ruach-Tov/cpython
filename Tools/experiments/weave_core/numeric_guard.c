#include "numeric_bounds.h"

static PyObject *
dispatch(PyObject *self, PyObject *row)
{
    PyObject *original = PyTuple_GET_ITEM(self,0);
    PyObject *candidate = PyTuple_GET_ITEM(self,1);
    PyObject *copy = snapshot(self,row);
    if (!copy) {
        if (PyErr_Occurred()) return NULL;
        return PyObject_CallOneArg(original,row);
    }
    PyObject *result = PyObject_CallOneArg(candidate,copy);
    Py_DECREF(copy);
    return result;
}

static PyMethodDef invoke = {"dispatch",dispatch,METH_O,NULL};

static PyObject *
make(PyObject *module, PyObject *args)
{
    PyObject *a,*b,*keys,*bounds;
    if (!PyArg_ParseTuple(args,"OOOO",&a,&b,&keys,&bounds)) return NULL;
    if (!PyTuple_CheckExact(keys) || !PyBytes_CheckExact(bounds) ||
        PyTuple_GET_SIZE(keys)>16 || PyBytes_GET_SIZE(bounds)!=25*PyTuple_GET_SIZE(keys))
        goto invalid;
    for (Py_ssize_t i=0;i<PyTuple_GET_SIZE(keys);i++) {
        if (!PyUnicode_CheckExact(PyTuple_GET_ITEM(keys,i))) goto invalid;
    }
    return PyCFunction_New(&invoke,args);
invalid:
    PyErr_SetString(PyExc_ValueError,"invalid domain encoding");
    return NULL;
}

static PyMethodDef methods[] = {{"make",make,METH_VARARGS,NULL},{NULL}};
static struct PyModuleDef module = {
    PyModuleDef_HEAD_INIT,"_numeric_guard",NULL,-1,methods
};
PyMODINIT_FUNC
PyInit__numeric_guard(void)
{
    return PyModule_Create(&module);
}
