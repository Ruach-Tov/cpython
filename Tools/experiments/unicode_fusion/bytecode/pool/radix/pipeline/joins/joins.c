/* Exact builtins only. No callbacks during either walk. */
#include <Python.h>
#ifdef Py_GIL_DISABLED
#error "Borrowed list storage requires the GIL"
#endif

static inline int
sequence(PyObject *v)
{
    return PyList_CheckExact(v) || PyTuple_CheckExact(v);
}

static inline Py_ssize_t
trim(PyObject *s, Py_ssize_t n)
{
    int kind = PyUnicode_KIND(s);
    const void *p = PyUnicode_DATA(s);
    while (n && Py_UNICODE_ISSPACE(PyUnicode_READ(kind, p, n-1))) {
        n--;
    }
    return n;
}

/* Measure a piece in reverse traversal. Only the last retained piece
   can have a partial prefix. Its discarded characters cannot widen out. */
static inline int
measure(PyObject *s, Py_ssize_t *length, Py_UCS4 *maxchar)
{
    Py_ssize_t n = PyUnicode_GET_LENGTH(s);
    if (!n) {
        return 1;
    }
    if (!*length) {
        Py_ssize_t keep = trim(s, n);
        if (!keep) {
            return 1;
        }
        if (keep != n) {
            int kind = PyUnicode_KIND(s);
            const void *p = PyUnicode_DATA(s);
            for (Py_ssize_t i = 0; i < keep; i++) {
                Py_UCS4 ch = PyUnicode_READ(kind, p, i);
                *maxchar = Py_MAX(*maxchar, ch);
            }
            *length = keep;
            return 1;
        }
    }
    if (n > PY_SSIZE_T_MAX - *length) {
        return 0;
    }
    *length += n;
    Py_UCS4 limit = PyUnicode_MAX_CHAR_VALUE(s);
    *maxchar = Py_MAX(*maxchar, limit);
    return 1;
}

static inline Py_ssize_t
copy_piece(int kind, void *dst, Py_ssize_t pos, PyObject *s, Py_ssize_t room)
{
    Py_ssize_t n = Py_MIN(PyUnicode_GET_LENGTH(s), room);
    int src_kind = PyUnicode_KIND(s);
    const void *src = PyUnicode_DATA(s);
    if (n == 1) {
        PyUnicode_WRITE(kind, dst, pos, PyUnicode_READ(src_kind, src, 0));
    }
    else if (kind == src_kind) {
        memcpy((char *)dst + pos * kind, src, n * kind);
    }
    else {
        for (Py_ssize_t j = 0; j < n; j++) {
            PyUnicode_WRITE(kind, dst, pos + j, PyUnicode_READ(src_kind, src, j));
        }
    }
    return pos + n;
}

static PyObject *
attempt(PyObject *self, PyObject *const *args, Py_ssize_t nargs)
{
    if (nargs != 3) {
        PyErr_SetString(PyExc_TypeError, "expected rows, inner and outer separator");
        return NULL;
    }
    PyObject *rows = args[0], *inner = args[1], *outer = args[2];
    if (!sequence(rows) || !PyUnicode_CheckExact(inner) || !PyUnicode_CheckExact(outer)) {
        Py_RETURN_NONE;
    }
    Py_ssize_t m = PySequence_Fast_GET_SIZE(rows);
    /* Reject non-sequence rows before walking any cells. */
    for (Py_ssize_t i = 0; i < m; i++) {
        if (!sequence(PySequence_Fast_GET_ITEM(rows, i))) {
            Py_RETURN_NONE;
        }
    }
    /* Cost hint only. Sample up to three wide rows before committing to
       the two passes. A miss preserves the original expression. */
    if (!PyUnicode_GET_LENGTH(inner) && m) {
        int pairs = 0, repeats = 0;
        for (Py_ssize_t i = 0; i < 3 && i < m; i++) {
            PyObject *row = PySequence_Fast_GET_ITEM(rows, i == 0 ? 0 :
                                                    i == 1 ? m-1 : m/2);
            Py_ssize_t n = PySequence_Fast_GET_SIZE(row);
            if (n >= 32) {
                PyObject **items = PySequence_Fast_ITEMS(row);
                for (Py_ssize_t j = 0; j < 16; j++) {
                    Py_ssize_t k = j * (n / 16);
                    repeats += items[k] == items[k+1];
                }
                pairs += 16;
            }
        }
        if (pairs && repeats * 4 < pairs) {
            Py_RETURN_NONE;
        }
    }
    Py_ssize_t local[64], *lengths = local;
    if (m > 64) {
        if ((size_t)m > SIZE_MAX / sizeof(*lengths)) {
            Py_RETURN_NONE;
        }
        lengths = PyMem_Malloc((size_t)m * sizeof(*lengths));
        if (!lengths) {
            return PyErr_NoMemory();
        }
    }
    PyObject *out = NULL;
    Py_ssize_t total = 0, gap = PyUnicode_GET_LENGTH(outer);
    int separated = PyUnicode_GET_LENGTH(inner) != 0;
    Py_UCS4 maxchar = m > 1 ? PyUnicode_MAX_CHAR_VALUE(outer) : 127;
    for (Py_ssize_t i = 0; i < m; i++) {
        PyObject *row = PySequence_Fast_GET_ITEM(rows, i);
        Py_ssize_t length = 0;
        for (Py_ssize_t j = PySequence_Fast_GET_SIZE(row); j-- > 0;) {
            PyObject *v = PySequence_Fast_GET_ITEM(row, j);
            if (!PyUnicode_CheckExact(v)) {
                goto miss;
            }
            if (!separated && PyUnicode_GET_LENGTH(v) == 1) {
                Py_ssize_t last = j;
                while (j && PySequence_Fast_GET_ITEM(row, j-1) == v) {
                    j--;
                }
                Py_UCS4 ch = PyUnicode_READ_CHAR(v, 0);
                if (!length && Py_UNICODE_ISSPACE(ch)) {
                    continue;
                }
                Py_ssize_t count = last - j + 1;
                if (count > PY_SSIZE_T_MAX - length) {
                    goto miss;
                }
                length += count;
                maxchar = Py_MAX(maxchar, ch);
                continue;
            }
            if (!measure(v, &length, &maxchar) ||
                (separated && j && !measure(inner, &length, &maxchar))) {
                goto miss;
            }
        }
        if (i && gap > PY_SSIZE_T_MAX - total) {
            goto miss;
        }
        total += i ? gap : 0;
        if (length > PY_SSIZE_T_MAX - total) {
            goto miss;
        }
        total += length;
        lengths[i] = length;
    }
    out = PyUnicode_New(total, maxchar);
    if (!out || !total) {
        goto done;
    }
    int kind = PyUnicode_KIND(out);
    void *dst = PyUnicode_DATA(out);
    Py_ssize_t pos = 0;
    for (Py_ssize_t i = 0; i < m; i++) {
        if (i && gap) {
            pos = copy_piece(kind, dst, pos, outer, gap);
        }
        PyObject *row = PySequence_Fast_GET_ITEM(rows, i);
        Py_ssize_t end = pos + lengths[i];
        for (Py_ssize_t j = 0; pos < end; j++) {
            if (separated && j) {
                pos = copy_piece(kind, dst, pos, inner, end - pos);
                if (pos == end) {
                    break;
                }
            }
            PyObject *v = PySequence_Fast_GET_ITEM(row, j);
            if (!separated && PyUnicode_GET_LENGTH(v) == 1) {
                Py_ssize_t begin = j;
                while (j + 1 < PySequence_Fast_GET_SIZE(row) &&
                       j - begin + 1 < end - pos &&
                       PySequence_Fast_GET_ITEM(row, j+1) == v) {
                    j++;
                }
                Py_ssize_t count = j - begin + 1;
                Py_UCS4 ch = PyUnicode_READ_CHAR(v, 0);
                if (kind == 1) {
                    memset((Py_UCS1 *)dst + pos, ch, count);
                }
                else if (kind == 2) {
                    for (Py_ssize_t k = 0; k < count; k++) {
                        ((Py_UCS2 *)dst)[pos+k] = ch;
                    }
                }
                else {
                    for (Py_ssize_t k = 0; k < count; k++) {
                        ((Py_UCS4 *)dst)[pos+k] = ch;
                    }
                }
                pos += count;
            }
            else {
                pos = copy_piece(kind, dst, pos, v, end - pos);
            }
        }
    }
    assert(pos == total);
    goto done;
miss:
    out = Py_NewRef(Py_None);
done:
    if (lengths != local) {
        PyMem_Free(lengths);
    }
    return out;
}

static PyMethodDef methods[] = {
    {"attempt", _PyCFunction_CAST(attempt), METH_FASTCALL, NULL},
    {NULL, NULL, 0, NULL}
};
static struct PyModuleDef module = {
    PyModuleDef_HEAD_INIT, "_weave_joins", NULL, -1, methods
};
PyMODINIT_FUNC
PyInit__weave_joins(void)
{
    return PyModule_Create(&module);
}
