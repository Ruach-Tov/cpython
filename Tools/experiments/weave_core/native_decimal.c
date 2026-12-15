/* Exact decimal stack for Weave. All row state is local to run(). */
#include <Python.h>
#include <stdint.h>
#include <math.h>

typedef __int128 Wide;
typedef unsigned __int128 UWide;
typedef struct {
    int64_t coefficient;
    int32_t exponent;
    int32_t negative;
} Number;

_Static_assert(sizeof(Number) == 16, "unexpected decimal layout");

enum { LOAD, ADD, SUB, MUL, DIV };
enum { TEXT, CSV, BINARY32, BINARY64, RATIONAL };
enum { LIMIT = 512, MAX_WORDS = 256 };

static int
normalize(Wide c, int e, int negative_zero, Number *out)
{
    if (!c) {
        *out = (Number){0, 0, negative_zero};
        return 1;
    }
    while (c % 10 == 0) {
        c /= 10;
        e++;
    }
    if (c < INT64_MIN || c > INT64_MAX || e < -LIMIT || e > LIMIT) return 0;
    *out = (Number){(int64_t)c, e, c < 0};
    return 1;
}

/* Decline non-ASCII, separators and long spellings to the original grammar.
 * A short literal has at most 37 significant digits in the scratch word. */
static int
parse(PyObject *text, Number *out)
{
    if (!PyUnicode_CheckExact(text) || !PyUnicode_IS_ASCII(text)) return 0;
    Py_ssize_t size = PyUnicode_GET_LENGTH(text);
    if (!size || size > 37) return 0;
    const unsigned char *s = PyUnicode_1BYTE_DATA(text), *end = s + size;
    int neg = *s == '-';
    if (neg || *s == '+') s++;
    Wide c = 0;
    int point = 0, digits = 0, e = 0;
    while (s < end) {
        unsigned d = *s - '0';
        if (d < 10) {
            c = c * 10 + d;
            digits++;
            e -= point;
        }
        else if (!point && *s == '.') point = 1;
        else break;
        s++;
    }
    if (!digits) return 0;
    if (s < end) {
        if (*s != 'e' && *s != 'E') return 0;
        if (++s == end) return 0;
        int minus = *s == '-';
        if ((minus || *s == '+') && ++s == end) return 0;
        int power = 0;
        while (s < end) {
            unsigned d = *s++ - '0';
            if (d > 9) return 0;
            power = power * 10 + d;
            if (power > 4096) return 0;
        }
        e += minus ? -power : power;
    }
    return normalize(neg ? -c : c, e, neg, out);
}

static uint64_t
magnitude(Number x)
{
    uint64_t v = (uint64_t)x.coefficient;
    return x.negative ? 0-v : v;
}

static int
divide(Number a, Number b, Number *out)
{
    if (!b.coefficient) return 0;
    int neg = a.negative ^ b.negative;
    if (!a.coefficient) return normalize(0, 0, neg, out);
    uint64_t x = magnitude(a), y = magnitude(b);
    uint64_t u = x, v = y;
    while (v) {
        uint64_t r = u % v;
        u = v;
        v = r;
    }
    x /= u;
    y /= u;
    int e = a.exponent - b.exponent;
    /* In lowest terms only factors 2 and 5 admit finite decimal digits.
     * Each step consumes one denominator factor by introducing a decade.
     * The coprime numerator cannot acquire trailing decimal zeros here. */
    while (y > 1) {
        unsigned factor;
        if (!(y % 2)) factor = 2;
        else if (!(y % 5)) factor = 5;
        else return 0;
        y /= factor;
        if (__builtin_mul_overflow(x, 10u / factor, &x)) return 0;
        e--;
    }
    return normalize(neg ? -(Wide)x : (Wide)x, e, neg, out);
}

static int
binary(int op, Number a, Number b, Number *out)
{
    if (op == DIV) return divide(a, b, out);
    if (op == MUL)
        return normalize((Wide)a.coefficient * b.coefficient,
                         a.exponent + b.exponent, a.negative ^ b.negative, out);
    Wide x = a.coefficient, y = b.coefficient;
    if (op == SUB) y = -y;
    int neg = a.negative && (b.negative ^ (op == SUB));
    if (!x) return normalize(y, b.exponent, neg, out);
    if (!y) return normalize(x, a.exponent, 0, out);
    int delta = a.exponent - b.exponent;
    /* 2**63 * (10**19 + 1) fits in signed 128 bits. */
    if (delta > 19 || delta < -19) return 0;
    while (delta > 0) { x *= 10; delta--; }
    while (delta < 0) { y *= 10; delta++; }
    return normalize(x+y, Py_MIN(a.exponent,b.exponent), 0, out);
}

/* |coefficient| <= 2**63, so the integer part needs at most 19+LIMIT
 * digits. Exact decimal text uses the same spelling as the rational oracle. */
static PyObject *
render(Number a, int sink)
{
    char buf[LIMIT+32], digits[20];
    char *p = buf;
    if (a.negative) *p++ = '-';
    uint64_t x = magnitude(a);
    int n = 0;
    do {
        digits[n++] = '0' + x % 10;
        x /= 10;
    } while (x);
    int point = n + a.exponent;
    if (point <= 0) *p++ = '0';
    for (int i = 0; i < point; i++) *p++ = i < n ? digits[n-1-i] : '0';
    *p++ = '.';
    if (point >= n) *p++ = '0';
    for (int i = point; i < n; i++) *p++ = i < 0 ? '0' : digits[n-1-i];
    if (sink == BINARY64) {
        *p = 0;
        double d = PyOS_string_to_double(buf, NULL, NULL);
        if (d == -1 && PyErr_Occurred()) return NULL;
        return PyFloat_FromDouble(d);
    }
    if (sink == CSV) { *p++ = '\r'; *p++ = '\n'; }
    return PyUnicode_FromStringAndSize(buf, p-buf);
}

static int
bits(UWide x)
{
    uint64_t high = x >> 64;
    return high ? 128 - __builtin_clzll(high) : 64 - __builtin_clzll((uint64_t)x);
}

/* For |e| <= 18, both operands fit within 123 bits. After alignment
 * the larger of the two is at most max(123,60+24) bits. The result
 * is normal or zero. Round once using the exact remainder. */
static PyObject *
binary32(Number a)
{
    if (!a.coefficient) return PyFloat_FromDouble(a.negative ? -0.0 : 0.0);
    UWide n = magnitude(a), d = 1;
    for (int i = 0; i < a.exponent; i++) n *= 10;
    for (int i = 0; i > a.exponent; i--) d *= 10;
    int e = bits(n) - bits(d);
    if (e >= 0 ? n < (d << e) : (n << -e) < d) e--;
    int shift = e - 23;
    if (shift > 0) d <<= shift;
    else n <<= -shift;
    uint32_t units = n / d;
    UWide twice = 2 * (n % d);
    units += twice > d || (twice == d && (units & 1));
    double value = ldexp((double)units, shift);
    return PyFloat_FromDouble(a.negative ? -value : value);
}

/* Resume with all live operands, including both sides of a failed op. */
static PyObject *
resume(PyObject *plan, PyObject *row, int pc, Number *stack, int top)
{
    PyObject *live = PyTuple_New(top);
    if (!live) return NULL;
    for (int i = 0; i < top; i++) {
        Number x = stack[i];
        PyObject *item = Py_BuildValue("(Lii)", (long long)x.coefficient,
                                       (int)x.exponent, (int)x.negative);
        if (!item) {
            Py_DECREF(live);
            return NULL;
        }
        PyTuple_SET_ITEM(live, i, item);
    }
    PyObject *answer = PyObject_CallMethod(plan, "_resume", "OiO", row, pc, live);
    Py_DECREF(live);
    return answer;
}

static PyObject *
run(PyObject *module, PyObject *const *args, Py_ssize_t nargs)
{
    if (nargs != 4 || !PyTuple_CheckExact(args[2]) ||
        PyTuple_GET_SIZE(args[2]) != 3 || !PyBool_Check(args[3])) goto invalid;
    PyObject *plan = args[0], *row = args[1], *spec = args[2];
    PyObject *words = PyTuple_GET_ITEM(spec, 0), *keys = PyTuple_GET_ITEM(spec, 1);
    PyObject *kind = PyTuple_GET_ITEM(spec, 2);
    int probe = args[3] == Py_True;
    if (!PyDict_CheckExact(row) || !PyBytes_CheckExact(words) ||
        !PyTuple_CheckExact(keys) || !PyLong_CheckExact(kind)) goto invalid;
    long sink = PyLong_AsLong(kind);
    if (sink < TEXT || sink > RATIONAL) goto invalid;
    Py_ssize_t cursor = 0;
    PyObject *key;
    while (PyDict_Next(row, &cursor, &key, NULL)) {
        if (!PyUnicode_CheckExact(key)) goto invalid;
    }
    Py_ssize_t size = PyBytes_GET_SIZE(words);
    if (!size || size % 2 || size > MAX_WORDS*2) goto invalid;
    const unsigned char *code = (const unsigned char *)PyBytes_AS_STRING(words);
    Number stack[MAX_WORDS];
    int top = 0, pc = 0;
    for (; pc < size/2; pc++) {
        int op = code[2*pc], arg = code[2*pc+1];
        if (op == LOAD) {
            if (arg >= PyTuple_GET_SIZE(keys)) goto invalid;
            key = PyTuple_GET_ITEM(keys, arg);
            if (!PyUnicode_CheckExact(key)) goto invalid;
            PyObject *v = PyDict_GetItemWithError(row, key);
            if (!v) {
                if (!PyErr_Occurred()) PyErr_SetObject(PyExc_KeyError, key);
                return NULL;
            }
            if (!parse(v, &stack[top])) break;
            top++;
        }
        else {
            if (top < 2 || op > DIV || arg) goto invalid;
            if (!binary(op, stack[top-2], stack[top-1], &stack[top-2])) break;
            top--;
        }
    }
    if (pc != size/2) {
        if (probe) return Py_BuildValue("(sii)", "promote", pc, top);
        return resume(plan, row, pc, stack, top);
    }
    if (top != 1) goto invalid;
    Number result = stack[0];
    int finish = sink == RATIONAL ||
        (sink == BINARY32 && (result.exponent < -18 || result.exponent > 18));
    if (probe) return Py_BuildValue("(sii)", finish ? "boundary" : "native", pc, top);
    if (finish) return resume(plan, row, pc, stack, top);
    if (sink == BINARY32) return binary32(result);
    return render(result, sink);
invalid:
    PyErr_SetString(PyExc_TypeError, "invalid decimal plan or non-string dictionary key");
    return NULL;
}

static PyMethodDef methods[] = {
    {"run", (PyCFunction)(void(*)(void))run, METH_FASTCALL, NULL},
    {NULL}
};
static struct PyModuleDef module = {
    PyModuleDef_HEAD_INIT, "_weave_decimal", NULL, -1, methods
};
PyMODINIT_FUNC
PyInit__weave_decimal(void)
{
    return PyModule_Create(&module);
}
