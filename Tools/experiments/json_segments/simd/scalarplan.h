#include "pycore_long.h"
// Same GIL and callback restrictions as arrayplan.h. The string opcodes
// occupy 0..16385. Numeric tape lengths below 1024 fit in the low ten bits.
enum {
    SP_NULL = 17000, SP_TRUE, SP_FALSE,
    SP_INT = 18000, SP_WIDE = 19000, SP_NUMBER = 20000, SP_REPEAT = 22000
};

static inline int
scalar_supported(PyObject *v, int allow_nan)
{
    if (v == Py_None || PyBool_Check(v) || plan_supported(v)) return 1;
    if (PyFloat_CheckExact(v))
        return allow_nan || isfinite(PyFloat_AS_DOUBLE(v));
    // Keep potentially recursive decimal conversions on the normal path.
    if (PyLong_CheckExact(v)) return _PyLong_NumBits(v) <= 2048;
    return 0;
}

static inline uint32_t
scalar_magnitude(int32_t value)
{
    return value < 0 ? 0u-(uint32_t)value : (uint32_t)value;
}

static inline int
scalar_digits(uint32_t v)
{
    if (v < 100) return 1 + (v >= 10);
    if (v < 10000) return 3 + (v >= 1000);
    if (v < 1000000) return 5 + (v >= 100000);
    if (v < 100000000) return 7 + (v >= 10000000);
    return 9 + (v >= 1000000000);
}

// Precondition: the absolute value fits into 64 bits. PyLong digits
// are unsigned magnitude, so this includes -2**63 and 2**64-1.
static inline uint64_t
scalar_wide(PyLongObject *x)
{
    Py_ssize_t n = _PyLong_DigitCount(x);
    uint64_t mag = 0;
    while (n) mag = (mag << PyLong_SHIFT) | x->long_value.ob_digit[--n];
    return mag;
}

static inline int
wide_digits(uint64_t x)
{
    if (x < 1000000000ULL) return scalar_digits((uint32_t)x);
    if (x < 1000000000000000000ULL)
        return 9 + scalar_digits((uint32_t)(x/1000000000ULL));
    return 19 + (x >= 10000000000000000000ULL);
}

static inline void
write_wide(Py_UCS1 *end, uint64_t mag)
{
    static const char pairs[] =
        "00010203040506070809101112131415161718192021222324"
        "25262728293031323334353637383940414243444546474849"
        "50515253545556575859606162636465666768697071727374"
        "75767778798081828384858687888990919293949596979899";
    while (mag >= 100) {
        end -= 2;
        memcpy(end, pairs + 2*(mag%100), 2);
        mag /= 100;
    }
    if (mag < 10) end[-1] = '0'+mag;
    else memcpy(end-2,pairs+2*mag,2);
}

// Stage integers wider than 64 bits and finite floats exactly once. Keep the
// formatting rules of this interpreter, including negative zero.
static int
scalar_number(PyObject *v, char **tape, size_t *used, size_t *cap)
{
    PyObject *digits = NULL;
    char *formatted = NULL;
    const char *src;
    if (PyLong_CheckExact(v)) {
        digits = PyLong_Type.tp_repr(v);
        if (!digits) return -1;
        src = PyUnicode_AsUTF8(digits);
        if (!src) { Py_DECREF(digits); return -1; }
    }
    else {
        double d = PyFloat_AS_DOUBLE(v);
        if (isfinite(d)) {
            formatted = PyOS_double_to_string(d, 'r', 0, Py_DTSF_ADD_DOT_0, NULL);
            if (!formatted) return -1;
            src = formatted;
        }
        else src = isnan(d) ? "NaN" : d < 0 ? "-Infinity" : "Infinity";
    }
    size_t len = strlen(src);
    int result = -1;
    if (len >= 1024 || *used > PY_SSIZE_T_MAX-len) goto done;
    if (*used + len > *cap) {
        size_t next = Py_MAX(*cap * 2, Py_MAX(256, *used+len));
        char *buf = PyMem_Realloc(*tape,next);
        if (!buf) goto done;
        *tape = buf;
        *cap = next;
    }
    memcpy(*tape + *used, src, len);
    *used += len;
    result = (int)len;
done:
    PyMem_Free(formatted);
    Py_XDECREF(digits);
    return result;
}

static PyObject *
scalar_array(PyObject *seq, PyObject *separator, int ascii, int allow_nan,
             Py_ssize_t first)
{
    Py_ssize_t n = PySequence_Fast_GET_SIZE(seq);
    PyObject **items = PySequence_Fast_ITEMS(seq);
    for (Py_ssize_t i=first; i<n; i++)
        if (!scalar_supported(items[i], allow_nan)) return NULL;
    Py_ssize_t sep = PyUnicode_GET_LENGTH(separator);
    Py_ssize_t total = 2 + (n-1)*sep;  // checked in plan_array
    uint16_t local[128];
    uint16_t *ops = n <= 128 ? local : PyMem_Malloc((size_t)n*sizeof(*ops));
    if (!ops) return NULL;
    JSONWriter w = {.plan_first=1, .ascii_only=ascii};
    PyObject *out = NULL;
    char *tape = NULL;
    size_t used = 0, cap = 0, cursor = 0;
    Py_UCS4 maxchar = 127;
    Py_ssize_t size = 0;
    for (Py_ssize_t i=0; i<n; i++) {
        PyObject *v = items[i];
        if (i && v == items[i-1]) {
            ops[i] = ops[i-1] >= SP_NUMBER ? SP_REPEAT+size : ops[i-1];
        }
        else if (v == Py_None) { ops[i] = SP_NULL; size = 4; }
        else if (v == Py_True) { ops[i] = SP_TRUE; size = 4; }
        else if (v == Py_False) { ops[i] = SP_FALSE; size = 5; }
        else if (PyUnicode_CheckExact(v)) {
            Py_ssize_t len = PyUnicode_GET_LENGTH(v);
            if (len > (PY_SSIZE_T_MAX-2)/6) goto done;
            if (!ascii && !PyUnicode_IS_ASCII(v)) maxchar = 255;
            size = vsize(&w,PyUnicode_1BYTE_DATA(v),len,ascii);
            ops[i] = size == len+2 ? 0 : !w.pending ? 1 : (uint16_t)(2+w.usedm);
            w.usedm += w.pending;
        }
        else if (PyLong_CheckExact(v) && _PyLong_IsCompact((PyLongObject *)v)) {
            int32_t x = (int32_t)_PyLong_CompactValue((PyLongObject *)v);
            size = scalar_digits(scalar_magnitude(x)) + (x < 0);
            ops[i] = SP_INT + size;
        }
        else if (PyLong_CheckExact(v) && _PyLong_NumBits(v) <= 64) {
            PyLongObject *x = (PyLongObject *)v;
            size = wide_digits(scalar_wide(x)) + _PyLong_IsNegative(x);
            ops[i] = SP_WIDE + size;
        }
        else {
            size = scalar_number(v,&tape,&used,&cap);
            if (size < 0) goto done;
            ops[i] = SP_NUMBER + size;
        }
        if (size > PY_SSIZE_T_MAX-total) goto done;
        total += size;
    }
    out = PyUnicode_New(total,maxchar);
    if (!out) goto done;
    Py_UCS1 *dst = PyUnicode_1BYTE_DATA(out);
    dst[0] = '[';
    Py_ssize_t pos = 1;
    for (Py_ssize_t i=0; i<n; i++) {
        if (i) {
            if (sep == 2) memcpy(dst+pos,PyUnicode_1BYTE_DATA(separator),2);
            else memcpy(dst+pos,PyUnicode_1BYTE_DATA(separator),sep);
            pos += sep;
        }
        PyObject *v = items[i];
        unsigned op = ops[i];
        if (op >= SP_NUMBER) {
            if (op >= SP_REPEAT) {
                size_t len = op-SP_REPEAT;
                memcpy(dst+pos,dst+pos-sep-len,len);
                pos += len;
            }
            else {
                size_t len = op-SP_NUMBER;
                memcpy(dst+pos,tape+cursor,len);
                pos += len;
                cursor += len;
            }
        }
        else if (op >= SP_WIDE) {
            PyLongObject *x = (PyLongObject *)v;
            if (_PyLong_IsNegative(x)) dst[pos] = '-';
            pos += op-SP_WIDE;
            write_wide(dst+pos,scalar_wide(x));
        }
        else if (op >= SP_INT) {
            int32_t x = (int32_t)_PyLong_CompactValue((PyLongObject *)v);
            uint32_t mag = scalar_magnitude(x);
            if (x < 0) dst[pos] = '-';
            pos += op-SP_INT;
            Py_ssize_t j = pos;
            do { dst[--j] = '0'+mag%10; mag /= 10; } while (mag);
        }
        else if (op == SP_TRUE) { memcpy(dst+pos,"true",4); pos+=4; }
        else if (op == SP_FALSE) { memcpy(dst+pos,"false",5); pos+=5; }
        else if (op == SP_NULL) { memcpy(dst+pos,"null",4); pos+=4; }
        else if (op == 0) {
            Py_ssize_t len = PyUnicode_GET_LENGTH(v);
            dst[pos++] = '"';
            memcpy(dst+pos,PyUnicode_1BYTE_DATA(v),len);
            pos += len;
            dst[pos++] = '"';
        }
        else {
            const uint64_t *saved = op == 1 ? NULL : w.arena+(op-2);
            pos = json_emit_escape(out,pos,v,ascii,saved);
        }
    }
    assert(pos == total-1 && cursor == used);
    dst[pos] = ']';
done:
    PyMem_Free(tape);
    PyMem_Free(w.arena);
    if (ops != local) PyMem_Free(ops);
    return out;
}
