// Included in v5 splitcore after np_bytes. Private GIL build only.
#include "pycore_opcode_utils.h"
#include "parse.h"

#define BR_LIMIT 128
enum { BR_READ, BR_CONST, BR_ADD, BR_MUL, BR_FIELD, BR_TEXT };
typedef struct {
    int op, arg;
    PyObject *lo, *hi;
} BridgeOp;

static int
br_length(int value, int format)
{
    unsigned int u = value < 0 ? -value : value;
    int radix;
    switch (format >> 8) {
        case 'b': radix = 2; break;
        case 'o': radix = 8; break;
        case 'x': case 'X': radix = 16; break;
        default: radix = 10;
    }
    int n = 1 + (value < 0);
    if (radix == 10) {
        while (u >= 10) {
            n++;
            u /= 10;
        }
    }
    else {
        while (u >= (unsigned)radix) {
            n++;
            u /= radix;
        }
    }
    return Py_MAX(n, format & 255);
}

static void
br_write(Nested *p, int value, int format)
{
    Py_ssize_t end = p->pos + br_length(value, format);
    if (value < 0) {
        np_char(p, '-');
    }
    unsigned int u = value < 0 ? -value : value;
    unsigned char *dst = p->data;
    int code = format >> 8;
    if (code == 0) {
        for (Py_ssize_t i = end; i > p->pos; u /= 10) {
            dst[--i] = '0' + (u % 10);
        }
    }
    else {
        const char *digits = code == 'X' ? "0123456789ABCDEF" : "0123456789abcdef";
        int shift = code == 'b' ? 1 : code == 'o' ? 3 : 4;
        for (Py_ssize_t i = end; i > p->pos; u >>= shift) {
            dst[--i] = digits[u & ((1u << shift) - 1)];
        }
    }
    p->pos = end;
}

static inline void
br_row(Nested *sink, BridgeOp *ops, int *emit, int emits,
       int *values, Py_ssize_t *cursor, bool more)
{
    Py_ssize_t k = *cursor;
    if (more) np_bytes(sink, ", ", 2);
    np_char(sink, '"');
    for (int j = 0; j < emits; j++) {
        BridgeOp *q = &ops[emit[j]];
        if (q->op == BR_TEXT) {
            np_bytes(sink, PyUnicode_1BYTE_DATA(q->lo), PyUnicode_GET_LENGTH(q->lo));
        }
        else {
            br_write(sink, values[k++], q->arg);
        }
    }
    np_char(sink, '"');
    *cursor = k;
}

// Recover an unusual short Unicode field (sign, whitespace, underscores or
// prefix) locally. No custom slicing, coercion or Python callbacks here.
// Return INT_MIN on a miss. Re-run Python for its original error location.
static int
br_recover(PyObject *s, BridgeOp *q)
{
    if (!PyUnicode_CheckExact(s) ||
        (q->lo != Py_None && (!PyLong_CheckExact(q->lo) ||
                               !_PyLong_IsCompact((PyLongObject *)q->lo))) ||
        (q->hi != Py_None && (!PyLong_CheckExact(q->hi) ||
                               !_PyLong_IsCompact((PyLongObject *)q->hi)))) {
        return INT_MIN;
    }
    Py_ssize_t n = PyUnicode_GET_LENGTH(s);
    Py_ssize_t a = q->lo == Py_None ? 0 : _PyLong_CompactValue((PyLongObject *)q->lo);
    Py_ssize_t b = q->hi == Py_None ? n : _PyLong_CompactValue((PyLongObject *)q->hi);
    Py_ssize_t size = PySlice_AdjustIndices(n, &a, &b, 1);
    if (size < 1 || size > 32) return INT_MIN;
    PyObject *part = PyUnicode_Substring(s, a, b);
    if (!part) return INT_MIN;
    PyObject *obj = PyLong_FromUnicodeObject(part, q->arg & 63);
    Py_DECREF(part);
    if (!obj) {
        if (PyErr_ExceptionMatches(PyExc_ValueError)) PyErr_Clear();
        return INT_MIN;
    }
    int result = _PyLong_IsCompact((PyLongObject *)obj)
        ? (int)_PyLong_CompactValue((PyLongObject *)obj) : INT_MIN;
    Py_DECREF(obj);
    return result;
}

// Validate the entire private tape before consuming any records.
// Each instruction is (operation, argument, lower or escaped text, upper).
static PyObject *
try_weave(PyObject *self, PyObject *args)
{
    PyObject *rows, *tape;
    if (!PyArg_ParseTuple(args, "OO:try_weave", &rows, &tape)) {
        return NULL;
    }
    if ((!PyList_CheckExact(rows) && !PyTuple_CheckExact(rows)) ||
        !PyTuple_CheckExact(tape) || PyTuple_GET_SIZE(tape) > BR_LIMIT) {
        Py_RETURN_NONE;
    }
    BridgeOp ops[BR_LIMIT];
    int emit[BR_LIMIT], depth = 0, fields = 0, emits = 0;
    int count = (int)PyTuple_GET_SIZE(tape);
    for (int j = 0; j < count; j++) {
        PyObject *item = PyTuple_GET_ITEM(tape, j);
        if (!PyTuple_CheckExact(item) || PyTuple_GET_SIZE(item) != 4) {
            Py_RETURN_NONE;
        }
        PyObject *op = PyTuple_GET_ITEM(item, 0);
        PyObject *arg = PyTuple_GET_ITEM(item, 1);
        if (!PyLong_CheckExact(op) || !PyLong_CheckExact(arg) ||
            !_PyLong_IsCompact((PyLongObject *)op) ||
            !_PyLong_IsCompact((PyLongObject *)arg)) {
            Py_RETURN_NONE;
        }
        BridgeOp *q = &ops[j];
        q->op = (int)_PyLong_CompactValue((PyLongObject *)op);
        q->arg = (int)_PyLong_CompactValue((PyLongObject *)arg);
        q->lo = PyTuple_GET_ITEM(item, 2);
        q->hi = PyTuple_GET_ITEM(item, 3);
        switch (q->op) {
            case BR_READ:
                if (q->arg < 0 || q->arg > 255 ||
                    (q->arg & 63) < 2 || (q->arg & 63) > 36) Py_RETURN_NONE;
                depth++;
                break;
            case BR_CONST:
                depth++;
                break;
            case BR_ADD: case BR_MUL:
                if (depth < 2) Py_RETURN_NONE;
                depth--;
                break;
            case BR_FIELD: {
                int code = q->arg >> 8;
                if (depth != 1 || (q->arg & 255) > 64 ||
                    !(code == 0 || code == 'x' || code == 'X' ||
                      code == 'b' || code == 'o')) Py_RETURN_NONE;
                depth = 0;
                fields++;
                emit[emits++] = j;
                break;
            }
            case BR_TEXT:
                if (depth || !PyUnicode_CheckExact(q->lo) ||
                    !PyUnicode_IS_ASCII(q->lo)) Py_RETURN_NONE;
                emit[emits++] = j;
                break;
            default:
                Py_RETURN_NONE;
        }
    }
    if (!fields || depth) Py_RETURN_NONE;
    Py_ssize_t n = PyList_CheckExact(rows) ? PyList_GET_SIZE(rows) : PyTuple_GET_SIZE(rows);
    if (n > PY_SSIZE_T_MAX / (Py_ssize_t)sizeof(int) / fields) Py_RETURN_NONE;
    Py_ssize_t size = n * fields;
    int local[64];
    // Try a padded row layout first. Width is a minimum, so verify
    // every actual field length before writing its row. Keep the
    // speculative allocation bounded and retry with full sizing on growth.
    bool direct = n && fields <= 64;
    Py_ssize_t stride = 4;  // quotes, comma and space
    for (int j = 0; j < emits && direct; j++) {
        BridgeOp *q = &ops[emit[j]];
        Py_ssize_t width = q->op == BR_TEXT ? PyUnicode_GET_LENGTH(q->lo) : q->arg & 255;
        if ((q->op == BR_FIELD && !width) || width > PY_SSIZE_T_MAX - stride) {
            direct = false;
        }
        else stride += width;
    }
    direct = direct && n <= (16 * 1024 * 1024) / stride;
retry:
    ;
    int *values = (direct || size <= 64) ? local : PyMem_Malloc((size_t)size * sizeof(int));
    if (!values) return PyErr_NoMemory();
    Nested p = {.total = 2};
    if (direct) {
        // First row omits the separator, balancing the two brackets.
        p.out = PyUnicode_New(stride * n, 127);
        if (!p.out) return NULL;
        p.data = PyUnicode_DATA(p.out);
        p.kind = PyUnicode_KIND(p.out);
        np_char(&p, '[');
    }
    Py_ssize_t k = 0;
    // The normal path uses no Python temporaries. Only exact inputs
    // can enter br_recover. Do not continue after a conversion error.
    for (Py_ssize_t i = 0; i < n; i++) {
        PyObject *s = PyList_CheckExact(rows) ? PyList_GET_ITEM(rows, i)
                                             : PyTuple_GET_ITEM(rows, i);
        if (!direct && !np_add(&p, i ? 4 : 2)) goto miss;
        int stack[BR_LIMIT];
        for (int j = 0; j < count; j++) {
            BridgeOp *q = &ops[j];
            switch (q->op) {
                case BR_READ: {
                    int x = weave_parse_digits(s, q->lo, q->hi,
                                               q->arg & 63, q->arg & 128);
                    if (x == INT_MIN) {
                        x = br_recover(s, q);
                        if (x == INT_MIN) goto miss;
                    }
                    stack[depth++] = x;
                    break;
                }
                case BR_CONST:
                    stack[depth++] = q->arg;
                    break;
                case BR_ADD: case BR_MUL: {
                    int64_t b = stack[--depth], a = stack[depth - 1];
                    int64_t x = q->op == BR_ADD ? a+b : a*b;
                    if (x < -INT_MAX || x > INT_MAX) goto miss;
                    stack[depth - 1] = (int)x;
                    break;
                }
                case BR_FIELD: {
                    int x = stack[--depth];
                    int width = br_length(x, q->arg);
                    if (direct && width != (q->arg & 255)) {
                        Py_DECREF(p.out);
                        direct = false;
                        goto retry;
                    }
                    if (!direct && !np_add(&p, width)) goto miss;
                    values[k++] = x;
                    break;
                }
                case BR_TEXT:
                    if (!direct && !np_add(&p, PyUnicode_GET_LENGTH(q->lo))) goto miss;
                    break;
            }
        }
        if (direct) {
            k = 0;
            br_row(&p, ops, emit, emits, values, &k, i != 0);
            k = 0;
        }
    }
    if (direct) {
        np_char(&p, ']');
        assert(p.pos == stride * n);
        return p.out;
    }
    p.out = PyUnicode_New(p.total, 127);
    if (p.out) {
        p.data = PyUnicode_DATA(p.out);
        p.kind = PyUnicode_KIND(p.out);
        k = 0;
        np_char(&p, '[');
        for (Py_ssize_t i = 0; i < n; i++) {
            br_row(&p, ops, emit, emits, values, &k, i != 0);
        }
        np_char(&p, ']');
        assert(p.pos == p.total && k == size);
    }
    if (values != local) PyMem_Free(values);
    return p.out;
miss:
    Py_XDECREF(p.out);
    if (values != local) PyMem_Free(values);
    if (PyErr_Occurred()) return NULL;
    Py_RETURN_NONE;
}
