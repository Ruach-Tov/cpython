/* A private plan is an immutable tuple of exact strings and (str, lo, hi)
   spans. Only the flat result is advertised as text. Full 3.12 C API. */
#include <Python.h>

static PyObject *
finish(PyObject *module, PyObject *parts)
{
    if (!PyTuple_CheckExact(parts)) {
        PyErr_SetString(PyExc_TypeError, "expected a tuple of parts");
        return NULL;
    }
    Py_ssize_t total = 0, at = 0;
    Py_UCS4 maxchar = 127;
    PyObject *result = NULL;
    for (int pass = 0; pass < 2; pass++) {
        if (pass) {
            result = PyUnicode_New(total, maxchar);
            if (!result) {
                return NULL;
            }
        }
        for (Py_ssize_t i = 0; i < PyTuple_GET_SIZE(parts); i++) {
            PyObject *item = PyTuple_GET_ITEM(parts, i);
            PyObject *s = item;
            Py_ssize_t lo = 0, hi;
            if (PyUnicode_CheckExact(item)) {
                hi = PyUnicode_GET_LENGTH(s);
            }
            else {
                if (!PyTuple_CheckExact(item) || PyTuple_GET_SIZE(item) != 3 ||
                    !PyUnicode_CheckExact(PyTuple_GET_ITEM(item, 0)) ||
                    !PyLong_CheckExact(PyTuple_GET_ITEM(item, 1)) ||
                    !PyLong_CheckExact(PyTuple_GET_ITEM(item, 2))) {
                    PyErr_SetString(PyExc_TypeError, "invalid span");
                    goto error;
                }
                s = PyTuple_GET_ITEM(item, 0);
                lo = PyLong_AsSsize_t(PyTuple_GET_ITEM(item, 1));
                if (lo == -1 && PyErr_Occurred()) {
                    goto error;
                }
                hi = PyLong_AsSsize_t(PyTuple_GET_ITEM(item, 2));
                if (hi == -1 && PyErr_Occurred()) {
                    goto error;
                }
                if (lo < 0 || hi < lo || hi > PyUnicode_GET_LENGTH(s)) {
                    PyErr_SetString(PyExc_ValueError, "invalid bounds");
                    goto error;
                }
            }
            Py_ssize_t n = hi - lo;
            if (!n) {
                continue;
            }
            if (pass) {
                if (PyUnicode_CopyCharacters(result, at, s, lo, n) < 0) {
                    goto error;
                }
                at += n;
                continue;
            }
            if (n > PY_SSIZE_T_MAX - total) {
                PyErr_SetString(PyExc_OverflowError, "plan too long");
                goto error;
            }
            total += n;
            Py_UCS4 limit = PyUnicode_MAX_CHAR_VALUE(s);
            if (limit <= maxchar) {
                continue;
            }
            if (n == PyUnicode_GET_LENGTH(s)) {
                maxchar = limit;
            }
            else {
                /* A slice may omit the one wide character in the source. */
                int kind = PyUnicode_KIND(s);
                void *data = PyUnicode_DATA(s);
                for (Py_ssize_t j = lo; j < hi; j++) {
                    Py_UCS4 ch = PyUnicode_READ(kind, data, j);
                    maxchar = Py_MAX(maxchar, ch);
                }
            }
        }
    }
    return result;
error:
    Py_XDECREF(result);
    return NULL;
}

static PyMethodDef methods[] = {
    {"finish", finish, METH_O, NULL},
    {NULL, NULL, 0, NULL}
};
static struct PyModuleDef def = {PyModuleDef_HEAD_INIT, "_spans", NULL, -1, methods};
PyMODINIT_FUNC PyInit__spans(void) { return PyModule_Create(&def); }
