/* Row-major native-endian numeric sink. A private bytearray owns the data
   until validation is complete. Never cache an address across a resize. */
#include <float.h>
#include <math.h>
#include <locale.h>
#include <fenv.h>
_Static_assert(sizeof(double) == 8 && sizeof(float) == 4 && DBL_MANT_DIG == 53 && FLT_MANT_DIG == 24, "requires binary64 and binary32");

enum { FLOAT_FIELD = 6, INTEGER_RESULT = 7 };
typedef struct {
    Py_ssize_t start, size;
    int doubled;
} NumericSpan;

typedef struct {
    PyObject *keys, *buffer;
    const unsigned char *code;
    const char *data;
    NumericSpan spans[DEMAND_SLOTS];
    Py_ssize_t used, stride;
    int count, width, item, nan;
    locale_t numeric;
    uint64_t affine;
    double scale[48], bias[48];
} Matrix;

static int
open_matrix(Matrix *m, PyObject *spec, Program *p, PyObject *source)
{
    PyObject *code, *params;
    if (!PyTuple_CheckExact(spec) ||
        !PyArg_ParseTuple(spec, "OOiiO", &m->keys, &code, &m->item, &m->nan, &params))
    {
        if (PyErr_Occurred()) return -1;
        goto invalid;
    }
    if (!PyTuple_CheckExact(m->keys) || PyTuple_GET_SIZE(m->keys) > DEMAND_SLOTS ||
        !PyBytes_CheckExact(code) || !PyBytes_GET_SIZE(code) ||
        PyBytes_GET_SIZE(code) > 96 || PyBytes_GET_SIZE(code) % 2 ||
        (m->item != 4 && m->item != 8) || (m->nan != 0 && m->nan != 1))
        goto invalid;
    m->count = (int)PyTuple_GET_SIZE(m->keys);
    for (int i = 0; i < m->count; i++)
        if (!PyUnicode_CheckExact(PyTuple_GET_ITEM(m->keys, i))) goto invalid;
    m->width = (int)PyBytes_GET_SIZE(code)/2;
    if (!PyTuple_CheckExact(params) || PyTuple_GET_SIZE(params) != m->width)
        goto invalid;
    m->stride = m->width * m->item;
    m->code = (const unsigned char *)PyBytes_AS_STRING(code);
    for (int i = 0; i < m->width; i++) {
        int op = m->code[2*i], arg = m->code[2*i+1];
        if (op == FLOAT_FIELD ? arg >= m->count :
            op == INTEGER_RESULT ? arg >= p->outputs : 1)
            goto invalid;
        PyObject *pair = PyTuple_GET_ITEM(params, i);
        if (pair == Py_None) continue;
        if (!PyTuple_CheckExact(pair) || PyTuple_GET_SIZE(pair) != 2 ||
            !PyFloat_CheckExact(PyTuple_GET_ITEM(pair, 0)) ||
            !PyFloat_CheckExact(PyTuple_GET_ITEM(pair, 1))) goto invalid;
        m->scale[i] = PyFloat_AS_DOUBLE(PyTuple_GET_ITEM(pair, 0));
        m->bias[i] = PyFloat_AS_DOUBLE(PyTuple_GET_ITEM(pair, 1));
        if (!isfinite(m->scale[i]) || !isfinite(m->bias[i]) ||
            (m->item == 4 && (fabs(m->scale[i]) > FLT_MAX ||
                              fabs(m->bias[i]) > FLT_MAX))) goto invalid;
        m->affine |= UINT64_C(1) << i;
    }
    if (fegetround() != FE_TONEAREST) {
        PyErr_SetString(PyExc_ValueError, "round-to-nearest required");
        return -1;
    }
    /* JSON offsets count characters. Non-ASCII documents use replay. */
    m->buffer = PyByteArray_FromStringAndSize(NULL, 0);
    if (!m->buffer) return -1;
    if (m->item == 4) {
        m->numeric = newlocale(LC_NUMERIC_MASK, "C", (locale_t)0);
        if (!m->numeric) {
            Py_DECREF(m->buffer);
            PyErr_SetFromErrno(PyExc_OSError);
            return -1;
        }
    }
    return 0;
invalid:
    PyErr_SetString(PyExc_ValueError, "invalid matrix program");
    return -1;
}

static void
discard_matrix(Matrix *m)
{
    if (m->numeric) freelocale(m->numeric);
    Py_DECREF(m->buffer);
}

static void
reset_matrix(Matrix *m)
{
    for (int i = 0; i < m->count; i++) m->spans[i].start = -1;
}

/* Round a positive, bounded decimal ratio with a single integer division.
   Here n < 10^15 and d <= 10^18. The normalized numerator is below
   2^24 * 10^18, and every nonzero result is a normal binary32. */
static inline float
fixed32(uint64_t n, uint64_t d)
{
    if (!n) return 0;
    int e = __builtin_clzll(d) - __builtin_clzll(n);
    if (e >= 0 ? n < (d << e) : (n << -e) < d) e--;
    uint64_t q, twice;
    if (d <= UINT64_C(100000000000)) {
        if (e <= 23) n <<= 23-e;
        else d <<= e-23;
        q = n / d;
        twice = 2 * (n % d);
    }
    else {
        /* Here n/d is below 10000, so the shift is positive. */
        __uint128_t wide = (__uint128_t)n << (23-e);
        q = wide / d;
        twice = 2 * (wide % d);
    }
    q += twice > d || (twice == d && (q & 1));
    /* Adding the implicit leading bit also handles a carry from rounding. */
    uint32_t bits = ((uint32_t)(e + 126) << 23) + (uint32_t)q;
    float result;
    memcpy(&result, &bits, sizeof(result));
    return result;
}

/* No rounding before the division. Up to 15 decimal digits and the
   corresponding powers of ten are exact in binary64. */
static int
parse_cell(Matrix *m, const char *s, Py_ssize_t n, double *result)
{
    static const double scale[] = {
        1, 1e1, 1e2, 1e3, 1e4, 1e5, 1e6, 1e7,
        1e8, 1e9, 1e10, 1e11, 1e12, 1e13, 1e14, 1e15, 1e16, 1e17, 1e18
    };
    if (!n || n > 127) return 0;
    int negative = *s == '-';
    int i = negative || *s == '+';
    int dot = -1, digits = 0;
    uint64_t value = 0;
    for (; i < n; i++) {
        unsigned d = (unsigned)(s[i] - '0');
        if (d < 10 && digits < 15) {
            digits++;
            value = value * 10 + d;
        }
        else if (s[i] == '.' && dot < 0) dot = digits;
        else break;
    }
    int places = dot < 0 ? 0 : digits-dot;
    if (digits && m->item == 4 && i < n && (s[i] == 'e' || s[i] == 'E')) {
        int j = i+1, minus = j < n && s[j] == '-';
        if (minus || (j < n && s[j] == '+')) j++;
        int start = j, exp = 0;
        while (j < n && (unsigned)(s[j]-'0') < 10 && exp <= 18)
            exp = 10*exp + (s[j++]-'0');
        if (j > start && j == n && exp <= 18) {
            places += minus ? exp : -exp;
            i = j;
        }
    }
    if (digits && i == n && m->item == 4) {
        if (places < 0 && digits-places <= 18) {
            value *= (uint64_t)scale[-places];
            places = 0;
        }
        if (places < 0 || places > 18) goto general;
        /* Both operands must be exactly representable before division.
           Integral tokens can round directly in the uint64 -> float cast. */
        if (!places || (value <= (1U << 24) && places <= 10)) {
            float f = (float)value;
            if (places) f /= (float)scale[places];
            *result = negative ? -f : f;
            return 1;
        }
        float f = fixed32(value, (uint64_t)scale[places]);
        *result = negative ? -f : f;
        return 1;
    }
    if (digits && i == n && m->item == 8) {
        double x = (double)value;
        if (dot >= 0) x /= scale[digits-dot];
        *result = negative ? -x : x;
        return 1;
    }
general: ;
    /* PyOS_string_to_double expects a terminated string. Reject partial
       parses, including embedded NUL. Python handles its extended syntax. */
    char local[128], *end;
    memcpy(local, s, n);
    local[n] = 0;
    if (m->item == 4) {
        /* Do not accept C hex floats or NaN payload syntax. */
        if (strpbrk(local, "xX(")) return 0;
        float f = strtof_l(local, &end, m->numeric);
        if (end != local+n) return 0;
        *result = f;  /* Widening a rounded binary32 is exact. */
        return 1;
    }
    double x = PyOS_string_to_double(local, &end, NULL);
    if (PyErr_Occurred()) {
        if (!PyErr_ExceptionMatches(PyExc_ValueError)) return -1;
        PyErr_Clear();
        return 0;
    }
    if (end != local+n) return 0;
    *result = x;
    return 1;
}

static int
emit_matrix(Matrix *m, Row *row)
{
    memset(row->totals, 0, sizeof(row->totals));
    if (!reduce_row(row)) return 0;
    if (!row->enabled) return 1;
    if (m->used > PY_SSIZE_T_MAX - m->stride) {
        PyErr_NoMemory();
        return -1;
    }
    Py_ssize_t need = m->used + m->stride;
    if (need > PyByteArray_GET_SIZE(m->buffer)) {
        Py_ssize_t extra = m->used ? m->used/2 : 7*m->stride;
        if (extra > PY_SSIZE_T_MAX-need) extra = 0;
        if (PyByteArray_Resize(m->buffer, need+extra) < 0) return -1;
    }
    char *dst = PyByteArray_AS_STRING(m->buffer) + m->used;
    uint32_t ready = 0;
    double cache[DEMAND_SLOTS];
    for (int i = 0; i < m->width; i++, dst += m->item) {
        int arg = m->code[2*i+1];
        double x;
        if (m->code[2*i] == INTEGER_RESULT) {
            if (!(row->enabled & BIT(arg))) return 0;
            int64_t v = row->totals[arg];
            x = m->item == 4 ? (double)(float)v : (double)v;
        }
        else {
            if (!(ready & BIT(arg))) {
                NumericSpan span = m->spans[arg];
                if (span.start < 0 || span.doubled) return 0;
                if (!span.size && m->nan) cache[arg] = NAN;
                else {
                    int ok = parse_cell(m, m->data + span.start, span.size, cache+arg);
                    if (ok <= 0) return ok;
                }
                ready |= BIT(arg);
            }
            x = cache[arg];
        }
        int transform = (m->affine >> i) & 1;
        if (m->item == 4) {
            float f = (float)x;
            if (transform) f = fmaf(f, (float)m->scale[i], (float)m->bias[i]);
            memcpy(dst, &f, sizeof(f));
        }
        else {
            if (transform) x = fma(x, m->scale[i], m->bias[i]);
            memcpy(dst, &x, sizeof(x));
        }
    }
    m->used = need;
    return 1;
}

static PyObject *
finish_matrix(Matrix *m)
{
    if (m->numeric) freelocale(m->numeric);
    if (PyByteArray_Resize(m->buffer, m->used) < 0) {
        Py_DECREF(m->buffer);
        return NULL;
    }
    return m->buffer;
}
