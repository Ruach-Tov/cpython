/* Dispatch for proved integer progressions. The caller supplies immutable
 * encoded bounds. Values are consumed only for this invocation. */
#include <Python.h>
#include <stdint.h>
#include <string.h>

static int
accepts(PyObject *text, const char *data)
{
    if (!PyUnicode_CheckExact(text) || !PyUnicode_IS_ASCII(text)) return 0;
    Py_ssize_t size = PyUnicode_GET_LENGTH(text);
    if (!size || size > 20) return 0;
    const unsigned char *s = PyUnicode_1BYTE_DATA(text);
    int neg = s[0]=='-';
    if (size==neg || (size-neg>1 && s[neg]=='0')) return 0;
    uint64_t n = 0;
    for (int i=neg; i<size; i++) {
        unsigned d = s[i]-'0';
        if (d>9 || __builtin_mul_overflow(n,10,&n) ||
                __builtin_add_overflow(n,d,&n)) return 0;
    }
    if (n>(uint64_t)INT64_MAX+neg || (!n && neg!=data[24])) return 0;
    int64_t lo, hi;
    uint64_t step;
    memcpy(&lo,data,8);
    memcpy(&hi,data+8,8);
    memcpy(&step,data+16,8);
    int64_t v = n > INT64_MAX ? INT64_MIN : (neg ? -(int64_t)n : (int64_t)n);
    if (v<lo || v>hi || !step) return 0;
    return step==1 || ((uint64_t)v-(uint64_t)lo)%step==0;
}

static PyObject *
dispatch(PyObject *self, PyObject *row)
{
    PyObject *original = PyTuple_GET_ITEM(self,0);
    PyObject *candidate = PyTuple_GET_ITEM(self,1);
    PyObject *keys = PyTuple_GET_ITEM(self,2);
    PyObject *bounds = PyTuple_GET_ITEM(self,3);
    Py_ssize_t n = PyTuple_GET_SIZE(keys);
    if (!PyDict_CheckExact(row) || PyDict_GET_SIZE(row)!=n) goto miss;
    PyObject *copy = PyDict_Copy(row);
    if (!copy) return NULL;
    if (PyDict_GET_SIZE(copy)!=n) goto reject;
    Py_ssize_t pos = 0;
    PyObject *key;
    while (PyDict_Next(copy,&pos,&key,NULL)) {
        if (!PyUnicode_CheckExact(key)) goto reject;
    }
    for (Py_ssize_t i=0; i<n; i++) {
        PyObject *v = PyDict_GetItemWithError(copy,PyTuple_GET_ITEM(keys,i));
        if (!v) {
            if (PyErr_Occurred()) { Py_DECREF(copy); return NULL; }
            goto reject;
        }
        if (!accepts(v,PyBytes_AS_STRING(bounds)+25*i)) goto reject;
    }
    PyObject *result = PyObject_CallOneArg(candidate,copy);
    Py_DECREF(copy);
    return result;
reject:
    Py_DECREF(copy);
miss:
    return PyObject_CallOneArg(original,row);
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
