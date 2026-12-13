/* Private GIL CPython 3.16 experiment. No callbacks while borrowing cells. */
#define Py_BUILD_CORE_MODULE
#include <Python.h>
#include "pycore_dict.h"
#ifdef Py_GIL_DISABLED
#error "Requires GIL"
#endif

/* Resolve symbolic fields once per canvas. Do not create instance dicts. */
static int
layout(PyTypeObject *type, Py_ssize_t offsets[5])
{
    static const char *names[] = {"_dots", "_marker", "fg", "bg", "_color_kwargs"};
    if (!PyType_HasFeature(type, Py_TPFLAGS_HEAPTYPE) ||
        !PyType_HasFeature(type, Py_TPFLAGS_INLINE_VALUES) ||
        !PyType_HasFeature(type, Py_TPFLAGS_MANAGED_DICT)) {
        return 0;
    }
    PyDictKeysObject *keys = ((PyHeapTypeObject *)type)->ht_cached_keys;
    if (keys == NULL || keys->dk_kind != DICT_KEYS_SPLIT) {
        return 0;
    }
    PyDictUnicodeEntry *entries = DK_UNICODE_ENTRIES(keys);
    for (int k = 0; k < 5; k++) {
        Py_ssize_t j;
        for (j = 0; j < keys->dk_nentries; j++) {
            PyObject *name = entries[j].me_key;
            if (name && PyUnicode_CheckExact(name) &&
                PyUnicode_CompareWithASCIIString(name, names[k]) == 0) {
                offsets[k] = j;
                break;
            }
        }
        if (j == keys->dk_nentries) {
            return 0;
        }
    }
    return 1;
}

static inline int
mask_of(PyObject *cell, PyTypeObject *type, const Py_ssize_t *slot, Py_ssize_t last)
{
    if (Py_TYPE(cell) != type) {
        return -1;
    }
    PyDictValues *fields = _PyObject_InlineValues(cell);
    if (!fields->valid || fields->capacity <= last) {
        return -1;
    }
    PyObject **v = fields->values;
    if (v[slot[1]] != Py_None || v[slot[2]] != Py_None || v[slot[3]] != Py_None) {
        return -1;
    }
    PyObject *kw = v[slot[4]], *bits = v[slot[0]];
    if (!kw || !PyDict_CheckExact(kw) || PyDict_GET_SIZE(kw) != 1 ||
        !bits || !PyLong_CheckExact(bits) || !PyUnstable_Long_IsCompact((PyLongObject *)bits)) {
        return -1;
    }
    /* A duplicate or unexpected keyword could raise before color() runs. */
    PyObject *key;
    Py_ssize_t pos = 0;
    if (!PyDict_Next(kw, &pos, &key, NULL) || !PyUnicode_CheckExact(key) ||
        !PyUnicode_IS_ASCII(key) || PyUnicode_GET_LENGTH(key) != 4 ||
        memcmp(PyUnicode_1BYTE_DATA(key), "mode", 4)) {
        return -1;
    }
    Py_ssize_t mask = PyUnstable_Long_CompactValue((PyLongObject *)bits);
    return mask >= 0 && mask <= 255 ? (int)mask : -1;
}

static PyObject *
emit(PyObject *self, PyObject *const *args, Py_ssize_t nargs)
{
    if (nargs != 4) {
        PyErr_SetString(PyExc_TypeError, "expected rows, separator, cell class, runs flag");
        return NULL;
    }
    PyObject *rows = args[0], *sep = args[1];
    if (!PyList_CheckExact(rows) || !PyUnicode_CheckExact(sep) ||
        !PyType_CheckExact(args[2]) || !PyBool_Check(args[3])) {
        Py_RETURN_NONE;
    }
    PyTypeObject *type = (PyTypeObject *)args[2];
    Py_ssize_t slot[5], last = 0;
    if (!layout(type, slot)) {
        Py_RETURN_NONE;
    }
    for (int i = 0; i < 5; i++) {
        last = Py_MAX(last, slot[i]);
    }
    Py_ssize_t h = PyList_GET_SIZE(rows), w = 0;
    for (Py_ssize_t i = 0; i < h; i++) {
        PyObject *row = PyList_GET_ITEM(rows, i);
        if (!PyList_CheckExact(row) || (i && PyList_GET_SIZE(row) != w)) {
            Py_RETURN_NONE;
        }
        w = PyList_GET_SIZE(row);
    }
    Py_ssize_t gap = PyUnicode_GET_LENGTH(sep);
    if (!w || w > PY_SSIZE_T_MAX / h ||
        (h > 1 && (gap > (PY_SSIZE_T_MAX - w*h)/(h-1) ||
                   PyUnicode_KIND(sep) > PyUnicode_2BYTE_KIND))) {
        Py_RETURN_NONE;
    }
    Py_ssize_t size = w*h + gap*(h-1);
    PyObject *out = PyUnicode_New(size, 0xffff);
    if (!out) {
        return NULL;
    }
    Py_UCS2 *dst = PyUnicode_2BYTE_DATA(out);
    for (Py_ssize_t i = h; i-- > 0;) {
        PyObject *row = PyList_GET_ITEM(rows, i);
        if (i != h-1) {
            for (Py_ssize_t k = 0; k < gap; k++) {
                *dst++ = (Py_UCS2)PyUnicode_READ_CHAR(sep, k);
            }
        }
        Py_ssize_t pending = 0;
        for (Py_ssize_t j = 0; j < w; j++) {
            int bits = mask_of(PyList_GET_ITEM(row, j), type, slot, last);
            if (bits < 0) {
                Py_DECREF(out);
                Py_RETURN_NONE;
            }
            if (args[3] == Py_True && bits == 0) {
                pending++;
                continue;
            }
            for (Py_ssize_t k = 0; k < pending; k++) {
                *dst++ = 0x2800;
            }
            pending = 0;
            *dst++ = (Py_UCS2)(0x2800 + bits);
        }
        for (Py_ssize_t k = 0; k < pending; k++) {
            *dst++ = 0x2800;
        }
    }
    return out;
}

static PyMethodDef methods[] = {
    {"emit", _PyCFunction_CAST(emit), METH_FASTCALL, NULL},
    {NULL, NULL, 0, NULL}
};
static struct PyModuleDef module = {
    PyModuleDef_HEAD_INIT, "_glyphs", NULL, -1, methods
};
PyMODINIT_FUNC
PyInit__glyphs(void)
{
    return PyModule_Create(&module);
}
