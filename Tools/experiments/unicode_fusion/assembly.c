#include "runs.h"

static PyObject *
realize(PyObject *snapshot, Run *runs, int html, int bytes)
{
    Size size = {0, 127, 0};
    int ok = plan_rows(snapshot, runs, html, bytes, &size);
    if (ok < 0) return NULL;
    if (!ok || size.surrogate) Py_RETURN_NONE;
    PyObject *result = bytes ? PyBytes_FromStringAndSize(NULL, size.size)
                             : PyUnicode_New(size.size, size.maximum);
    if (!result) {
        return NULL;
    }
    Output out = {bytes ? (void *)PyBytes_AS_STRING(result) : PyUnicode_DATA(result),
                  bytes ? 1 : PyUnicode_KIND(result), bytes, 0};
    if (write_rows(snapshot, runs, html, result, &out) < 0) {
        Py_DECREF(result);
        return NULL;
    }
    assert(out.at == size.size);
    return result;
}

static PyObject *
four_byte_slices(PyObject *snapshot)
{
    Size size = {0, 127, 0};
    int ok = fixed_size(snapshot, &size);
    if (ok < 0) return NULL;
    if (!ok) Py_RETURN_NONE;
    PyObject *result = PyBytes_FromStringAndSize(NULL, size.size);
    if (result) fixed_write(snapshot, (unsigned char *)PyBytes_AS_STRING(result));
    return result;
}

static PyObject *
assemble(PyObject *module, PyObject *args)
{
    int html, bytes, adaptive = 1;
    PyObject *source;
    if (!PyArg_ParseTuple(args, "Opp|p", &source, &html, &bytes, &adaptive)) {
        return NULL;
    }
    if (!PyList_CheckExact(source) && !PyTuple_CheckExact(source)) {
        Py_RETURN_NONE;
    }
    PyObject *snapshot = PyTuple_CheckExact(source) ? Py_NewRef(source) : PyList_AsTuple(source);
    if (!snapshot) {
        return NULL;
    }
    Py_ssize_t count = PyTuple_GET_SIZE(snapshot);
    /* Dense four-byte fields favor the interpreter's UTF-8 encoder.
       Sample at most 16 evenly spaced rows. This affects only strategy. */
    int flat = 0;
    if (bytes && adaptive && !html && count) {
        Py_ssize_t samples = Py_MIN(count, 16);
        int wide = 0;
        for (Py_ssize_t i = 0; i < samples; i++) {
            PyObject *s = PyTuple_GET_ITEM(snapshot, (count / samples) * i);
            if (PyUnicode_CheckExact(s) && PyUnicode_GET_LENGTH(s) >= 66 &&
                PyUnicode_KIND(s) == 4 && PyUnicode_READ_CHAR(s, 1) >= 65536 &&
                PyUnicode_READ_CHAR(s, PyUnicode_GET_LENGTH(s)/2) >= 65536) {
                wide++;
            }
        }
        flat = wide * 2 > samples;
    }
    if (flat) {
        PyObject *fixed = four_byte_slices(snapshot);
        if (fixed != Py_None) {
            Py_DECREF(snapshot);
            return fixed;
        }
        Py_DECREF(fixed);
    }
    Run local[16];
    Run *runs = !html || count <= 16 ? local : PyMem_Calloc(count, sizeof(Run));
    PyObject *result = runs ? realize(snapshot, runs, html, bytes && !flat) : PyErr_NoMemory();
    if (flat && result && result != Py_None) {
        PyObject *encoded = PyUnicode_AsUTF8String(result);
        Py_DECREF(result);
        result = encoded;
    }
    if (runs && runs != local) {
        PyMem_Free(runs);
    }
    Py_DECREF(snapshot);
    return result;
}

static int
scalar(PyObject *obj)
{
    return PyUnicode_CheckExact(obj) || PyLong_CheckExact(obj) ||
           PyFloat_CheckExact(obj) || PyBool_Check(obj) || obj == Py_None;
}

static PyObject *
singleton(PyObject *module, PyObject *obj)
{
    PyObject *k, *v;
    Py_ssize_t pos = 0;
    if (!PyDict_CheckExact(obj) || PyDict_GET_SIZE(obj) != 1 ||
        !PyDict_Next(obj, &pos, &k, &v) || !scalar(k) || !scalar(v)) {
        Py_RETURN_NONE;
    }
    Py_INCREF(k);
    Py_INCREF(v);
    PyObject *text = PyUnicode_FromFormat("{%R: %R}", k, v);
    Py_DECREF(v);
    Py_DECREF(k);
    if (!text) {
        return NULL;
    }
    return Py_BuildValue("NOO", text, Py_True, Py_False);
}

static PyMethodDef methods[] = {
    {"assemble", assemble, METH_VARARGS, NULL},
    {"singleton", singleton, METH_O, NULL},
    {NULL, NULL, 0, NULL}
};
static struct PyModuleDef def = {PyModuleDef_HEAD_INIT, "_assembly", NULL, -1, methods};
PyMODINIT_FUNC PyInit__assembly(void) { return PyModule_Create(&def); }
