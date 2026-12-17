/* Optional GCC/Clang accelerator for the fixed-point scan in recurrence.py. */
#include <Python.h>

typedef struct {
    long long width, prior, current, offset;
} Column;

static int
layout(PyObject *seq, Column *cols)
{
    if (!PyTuple_CheckExact(seq) || PyTuple_GET_SIZE(seq) < 1 ||
        PyTuple_GET_SIZE(seq) > 32) {
        PyErr_SetString(PyExc_ValueError, "expected 1..32 columns");
        return -1;
    }
    int n = (int)PyTuple_GET_SIZE(seq);
    for (int i = 0; i < n; i++) {
        Column *c = cols + i;
        PyObject *item = PyTuple_GET_ITEM(seq, i);
        if (!PyTuple_CheckExact(item) || PyTuple_GET_SIZE(item) != 4) {
            PyErr_SetString(PyExc_ValueError, "expected four column operands");
            return -1;
        }
        if (!PyArg_ParseTuple(item, "LLLL", &c->width, &c->prior,
                              &c->current, &c->offset)) {
            return -1;
        }
        if (c->width < 1 || c->width > 128) {
            PyErr_SetString(PyExc_ValueError, "invalid width");
            return -1;
        }
    }
    return n;
}

static int
emit(PyUnicodeWriter *out, long long x, int places, int width, char sep)
{
    char buf[132], *end = buf + sizeof(buf), *p = end;
    unsigned long long v = x < 0 ? 0ULL - (unsigned long long)x : (unsigned long long)x;
    for (int i = 0; i < places; i++) {
        *--p = '0' + v % 10;
        v /= 10;
    }
    if (places) {
        *--p = '.';
    }
    do {
        *--p = '0' + v % 10;
        v /= 10;
    } while (v);
    if (x < 0) {
        *--p = '-';
    }
    while (end - p < width) {
        *--p = ' ';
    }
    if (sep) {
        *--p = sep;
    }
    return PyUnicodeWriter_WriteASCII(out, p, end - p);
}

static PyObject *
render(PyObject *self, PyObject *args)
{
    long long a, b, d, start;
    int places, width;
    Py_ssize_t count;
    PyObject *regular, *last;
    if (!PyArg_ParseTuple(args, "LLLiLniOO", &a, &b, &d, &places,
                          &start, &count, &width, &regular, &last)) {
        return NULL;
    }
    if (d <= 0 || places < 0 || places > 18 || count < 0 ||
        width < 1 || width > 128) {
        return PyErr_Format(PyExc_ValueError, "invalid scan");
    }
    Column body[32], final[32];
    int n = layout(regular, body);
    if (n < 0) {
        return NULL;
    }
    int m = layout(last, final);
    if (m < 0) {
        return NULL;
    }
    Py_ssize_t size = width + 1;
    for (int j = 0; j < n; j++) {
        size += body[j].width + 1;
    }
    if (count > PY_SSIZE_T_MAX / size) {
        return PyErr_NoMemory();
    }
    PyUnicodeWriter *out = PyUnicodeWriter_Create(size * count);
    if (out == NULL) {
        return NULL;
    }
    for (Py_ssize_t i = 0; i < count; i++) {
        if ((i & 4095) == 0 && PyErr_CheckSignals() < 0) {
            goto fail;
        }
        long long num;
        if (__builtin_mul_overflow(a, start, &num) ||
            __builtin_add_overflow(num, b, &num)) {
            goto overflow;
        }
        long long q = num / d, r = num % d;
        /* |r| < d. If rounding is needed d >= 2, so q has room. */
        if (r < 0) {
            r = -r;
        }
        if (r > d - r || (r == d - r && q % 2 != 0)) {
            q += num < 0 ? -1 : 1;
        }
        if (emit(out, i + 1, 0, width, i ? '\n' : 0) < 0) {
            goto fail;
        }
        Column *cols = i + 1 == count ? final : body;
        int len = i + 1 == count ? m : n;
        for (int j = 0; j < len; j++) {
            Column c = cols[j];
            long long x, y;
            if (__builtin_mul_overflow(c.prior, start, &x) ||
                __builtin_mul_overflow(c.current, q, &y) ||
                __builtin_add_overflow(x, y, &x) ||
                __builtin_add_overflow(x, c.offset, &x)) {
                goto overflow;
            }
            if (emit(out, x, places, (int)c.width, ' ') < 0) {
                goto fail;
            }
        }
        start = q;
    }
    return PyUnicodeWriter_Finish(out);
overflow:
    PyErr_SetString(PyExc_OverflowError, "scan needs wider arithmetic");
fail:
    PyUnicodeWriter_Discard(out);
    return NULL;
}

static PyMethodDef methods[] = {
    {"render", render, METH_VARARGS, NULL},
    {NULL, NULL, 0, NULL}
};

static struct PyModuleDef module = {
    PyModuleDef_HEAD_INIT, "_affine_scan", NULL, -1, methods
};

PyMODINIT_FUNC
PyInit__affine_scan(void)
{
    return PyModule_Create(&module);
}
