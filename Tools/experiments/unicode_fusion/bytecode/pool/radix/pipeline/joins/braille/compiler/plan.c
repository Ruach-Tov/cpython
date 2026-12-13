/* Generic fixed-width character producer over exact, rectangular lists.
   Private GIL CPython 3.16 inline values. Plans are compiler-owned tuples. */
#define Py_BUILD_CORE_MODULE
#include <Python.h>
#include "pycore_dict.h"
#ifdef Py_GIL_DISABLED
#error "Requires the GIL"
#endif

typedef struct {
    PyTypeObject *type;
    PyObject *options;
    Py_ssize_t slot[16], last, n;
    Py_ssize_t base, limit;
} Plan;

static int
resolve(Plan *p, PyObject *names)
{
    PyTypeObject *type = p->type;
    if (!PyType_HasFeature(type, Py_TPFLAGS_HEAPTYPE) ||
        !PyType_HasFeature(type, Py_TPFLAGS_INLINE_VALUES) ||
        !PyType_HasFeature(type, Py_TPFLAGS_MANAGED_DICT)) {
        return 0;
    }
    PyDictKeysObject *keys = ((PyHeapTypeObject *)type)->ht_cached_keys;
    if (!keys || keys->dk_kind != DICT_KEYS_SPLIT) {
        return 0;
    }
    PyDictUnicodeEntry *entries = DK_UNICODE_ENTRIES(keys);
    p->n = PyTuple_GET_SIZE(names);
    if (p->n < 1 + (p->options != Py_None) || p->n > 16) {
        return 0;
    }
    for (int k = 0; k < p->n; k++) {
        PyObject *name = PyTuple_GET_ITEM(names, k);
        if (!PyUnicode_CheckExact(name)) {
            return 0;
        }
        Py_ssize_t j;
        for (j = 0; j < keys->dk_nentries; j++) {
            PyObject *key = entries[j].me_key;
            if (key && PyUnicode_CheckExact(key) && PyUnicode_Compare(key, name) == 0) {
                p->slot[k] = j;
                p->last = Py_MAX(p->last, j);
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
allowed(PyObject *kw, PyObject *options)
{
    if (!kw || !PyDict_CheckExact(kw)) {
        return 0;
    }
    PyObject *key;
    Py_ssize_t pos = 0;
    while (PyDict_Next(kw, &pos, &key, NULL)) {
        if (!PyUnicode_CheckExact(key)) {
            return 0;
        }
        Py_ssize_t k;
        for (k = 0; k < PyTuple_GET_SIZE(options); k++) {
            PyObject *option = PyTuple_GET_ITEM(options, k);
            if (key == option || (PyUnicode_CheckExact(option) && PyUnicode_Compare(key, option)==0)) {
                break;
            }
        }
        if (k == PyTuple_GET_SIZE(options)) {
            return 0;
        }
    }
    return 1;
}

static inline int
glyph(Plan *p, PyObject *cell)
{
    if (Py_TYPE(cell) != p->type) {
        return -1;
    }
    PyDictValues *fields = _PyObject_InlineValues(cell);
    if (!fields->valid || fields->capacity <= p->last) {
        return -1;
    }
    PyObject **v = fields->values;
    Py_ssize_t end = p->n - (p->options != Py_None);
    for (int i = 1; i < end; i++) {
        if (v[p->slot[i]] != Py_None) {
            return -1;
        }
    }
    if (p->options != Py_None && !allowed(v[p->slot[end]], p->options)) {
        return -1;
    }
    PyObject *num = v[p->slot[0]];
    if (!num || !PyLong_CheckExact(num) || !PyUnstable_Long_IsCompact((PyLongObject *)num)) {
        return -1;
    }
    Py_ssize_t offset = PyUnstable_Long_CompactValue((PyLongObject *)num);
    return offset < 0 || offset > p->limit - p->base ? -1 : (int)(p->base + offset);
}

static PyObject *
emit(PyObject *self, PyObject *const *args, Py_ssize_t nargs)
{
    if (nargs != 3 || !PyTuple_CheckExact(args[0]) || PyTuple_GET_SIZE(args[0]) != 5) {
        Py_RETURN_NONE;
    }
    PyObject *plan = args[0], *rows = args[1], *sep = args[2];
    PyObject *type = PyTuple_GET_ITEM(plan, 0), *names = PyTuple_GET_ITEM(plan, 1);
    PyObject *base = PyTuple_GET_ITEM(plan, 2), *reverse = PyTuple_GET_ITEM(plan, 3);
    PyObject *options = PyTuple_GET_ITEM(plan, 4);
    if (!PyList_CheckExact(rows) || !PyUnicode_CheckExact(sep) ||
        !PyType_CheckExact(type) || !PyTuple_CheckExact(names) ||
        !PyLong_CheckExact(base) || !PyBool_Check(reverse) ||
        (options != Py_None && !PyTuple_CheckExact(options))) {
        Py_RETURN_NONE;
    }
    Plan p = {.type = (PyTypeObject *)type, .options = options};
    p.base = PyLong_AsSsize_t(base);
    if (p.base < 0 || p.base > 0x10ffff || !resolve(&p, names)) {
        return PyErr_Occurred() ? NULL : Py_NewRef(Py_None);
    }
    /* Stay in one canonical Unicode width class, even for all-zero offsets. */
    p.limit = p.base < 128 ? 127 : p.base < 256 ? 255 : p.base < 65536 ? 65535 : 0x10ffff;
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
        (h > 1 && gap > (PY_SSIZE_T_MAX - w*h)/(h-1))) {
        Py_RETURN_NONE;
    }
    Py_UCS4 maxchar = (Py_UCS4)p.limit;
    if (h > 1) {
        maxchar = Py_MAX(maxchar, PyUnicode_MAX_CHAR_VALUE(sep));
    }
    PyObject *out = PyUnicode_New(w*h+gap*(h-1), maxchar);
    if (!out) {
        return NULL;
    }
    int kind = PyUnicode_KIND(out);
    void *data = PyUnicode_DATA(out);
    Py_ssize_t pos = 0;
    for (Py_ssize_t i = 0; i < h; i++) {
        PyObject *row = PyList_GET_ITEM(rows, reverse == Py_True ? h-1-i : i);
        if (i) {
            for (Py_ssize_t k = 0; k < gap; k++) {
                PyUnicode_WRITE(kind, data, pos, PyUnicode_READ_CHAR(sep,k));
                pos++;
            }
        }
        for (Py_ssize_t j = 0; j < w; j++) {
            int ch = glyph(&p, PyList_GET_ITEM(row,j));
            if (ch < 0) {
                Py_DECREF(out);
                Py_RETURN_NONE;
            }
            PyUnicode_WRITE(kind, data, pos, ch);
            pos++;
        }
    }
    return out;
}

static PyMethodDef methods[] = {
    {"emit", _PyCFunction_CAST(emit), METH_FASTCALL, NULL},
    {NULL, NULL, 0, NULL}
};
static struct PyModuleDef module = {
    PyModuleDef_HEAD_INIT, "_charplan", NULL, -1, methods
};
PyMODINIT_FUNC
PyInit__charplan(void)
{
    return PyModule_Create(&module);
}
