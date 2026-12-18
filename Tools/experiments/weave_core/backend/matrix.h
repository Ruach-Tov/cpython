/* Row-major native-endian numeric sink. A private bytearray owns the data
   until validation is complete. Never cache an address across a resize. */
#include <float.h>
#include <math.h>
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
} Matrix;

static int
open_matrix(Matrix *m, PyObject *spec, Program *p, PyObject *source)
{
    PyObject *code;
    if (!PyTuple_CheckExact(spec) ||
        !PyArg_ParseTuple(spec, "OOii", &m->keys, &code, &m->item, &m->nan))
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
    m->stride = m->width * m->item;
    m->code = (const unsigned char *)PyBytes_AS_STRING(code);
    for (int i = 0; i < m->width; i++) {
        int op = m->code[2*i], arg = m->code[2*i+1];
        if (op == FLOAT_FIELD ? arg >= m->count :
            op == INTEGER_RESULT ? arg >= p->outputs : 1)
            goto invalid;
    }
    /* JSON offsets count characters. Non-ASCII documents use replay. */
    m->buffer = PyByteArray_FromStringAndSize(NULL, 0);
    return m->buffer ? 0 : -1;
invalid:
    PyErr_SetString(PyExc_ValueError, "invalid matrix program");
    return -1;
}

static void
reset_matrix(Matrix *m)
{
    for (int i = 0; i < m->count; i++) m->spans[i].start = -1;
}

/* No rounding before the division. Up to 15 decimal digits and the
   corresponding powers of ten are exact in binary64. */
static int
parse_cell(const char *s, Py_ssize_t n, double *result)
{
    static const double scale[] = {
        1, 1e1, 1e2, 1e3, 1e4, 1e5, 1e6, 1e7,
        1e8, 1e9, 1e10, 1e11, 1e12, 1e13, 1e14, 1e15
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
    if (digits && i == n) {
        double x = (double)value;
        if (dot >= 0) x /= scale[digits-dot];
        *result = negative ? -x : x;
        return 1;
    }
    /* PyOS_string_to_double expects a terminated string. Reject partial
       parses, including embedded NUL. Python handles its extended syntax. */
    char local[128], *end;
    memcpy(local, s, n);
    local[n] = 0;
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
    fresh_totals(row);
    int status = reduce_row(row);
    if (status <= 0) return status;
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
            if (row->wide[arg]) {
                x = PyLong_AsDouble(row->wide[arg]);
                if (x == -1.0 && PyErr_Occurred()) return -1;
            }
            else x = (double)row->totals[arg];
        }
        else {
            if (!(ready & BIT(arg))) {
                NumericSpan span = m->spans[arg];
                if (span.start < 0 || span.doubled) return 0;
                if (!span.size && m->nan) cache[arg] = NAN;
                else {
                    int ok = parse_cell(m->data + span.start, span.size, cache+arg);
                    if (ok <= 0) return ok;
                }
                ready |= BIT(arg);
            }
            x = cache[arg];
        }
        if (m->item == 4) {
            /* At the midpoint above FLT_MAX ties round to infinity.
               Avoid an out-of-range C cast and version-dependent array('f') errors. */
            if (fabs(x) > FLT_MAX)
                x = copysign(fabs(x) < 0x1.ffffffp127 ? FLT_MAX : INFINITY, x);
            float f = (float)x;
            memcpy(dst, &f, sizeof(f));
        }
        else memcpy(dst, &x, sizeof(x));
    }
    m->used = need;
    return 1;
}

static PyObject *
finish_matrix(Matrix *m)
{
    if (PyByteArray_Resize(m->buffer, m->used) < 0) {
        Py_DECREF(m->buffer);
        return NULL;
    }
    return m->buffer;
}
