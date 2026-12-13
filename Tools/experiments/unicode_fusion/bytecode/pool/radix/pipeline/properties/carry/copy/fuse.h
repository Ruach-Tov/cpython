/* Output-required experiments. A completed Plan owns only the result. */
#if defined(__x86_64__) && defined(__GNUC__) && !defined(WEAVE_PORTABLE)
#  include <immintrin.h>
#  define VECTOR_COPY 1
static int have_shifts, have_lookup;

/* Variable shifts produce zero for counts >= 64. Subtraction wraps
   for the low half, so each ASCII byte contributes to just one mask.
   Non-ASCII bytes contribute to neither. */
__attribute__((target("avx512f")))
static Alphabet
collect_bytes(const unsigned char *src, unsigned char *dst, Py_ssize_t n)
{
    __m512i lo = _mm512_setzero_si512(), hi = lo;
    __m512i one = _mm512_set1_epi64(1);
    for (Py_ssize_t i = 0; i < n; i += 8) {
        __m128i bytes = _mm_loadl_epi64((const __m128i *)(src+i));
        if (dst) {
            _mm_storel_epi64((__m128i *)(dst+i), bytes);
        }
        __m512i x = _mm512_cvtepu8_epi64(bytes);
        __m512i y = _mm512_sub_epi64(x, _mm512_set1_epi64(64));
        lo = _mm512_or_si512(lo, _mm512_sllv_epi64(one, x));
        hi = _mm512_or_si512(hi, _mm512_sllv_epi64(one, y));
    }
    return (Alphabet){{_mm512_reduce_or_epi64(lo), _mm512_reduce_or_epi64(hi)}};
}

/* Output and one policy are both required. */
__attribute__((target("avx512f,avx512bw,avx512vbmi")))
static int
copy_clean(const unsigned char *src, unsigned char *dst, Py_ssize_t n, const Policy *p)
{
    __m512i lo = _mm512_loadu_si512(p->reject);
    __m512i hi = _mm512_loadu_si512(p->reject + 64);
    __m512i flags = _mm512_setzero_si512();
    /* A first-block hit settles the query. Finish with bulk copy. */
    if (n >= 1024) {
        __m512i x = _mm512_loadu_si512(src);
        _mm512_storeu_si512(dst, x);
        __m512i bad = _mm512_permutex2var_epi8(lo, x, hi);
        if (_mm512_test_epi8_mask(bad, bad) & ~_mm512_movepi8_mask(x)) {
            memcpy(dst + 64, src + 64, n - 64);
            return 0;
        }
        src += 64;
        dst += 64;
        n -= 64;
    }
    while (n >= 64) {
        __m512i x = _mm512_loadu_si512(src);
        _mm512_storeu_si512(dst, x);
        __m512i bad = _mm512_permutex2var_epi8(lo, x, hi);
        flags = _mm512_or_si512(flags, _mm512_maskz_mov_epi8(~_mm512_movepi8_mask(x), bad));
        src += 64;
        dst += 64;
        n -= 64;
    }
    int ok = !_mm512_test_epi8_mask(flags, flags);
    while (n--) {
        unsigned char c = *src++;
        *dst++ = c;
        if (c < 128 && p->reject[c]) {
            ok = 0;
        }
    }
    return ok;
}

/* Single-policy control. Ignore the top half of Latin-1. */
__attribute__((target("avx512f,avx512bw,avx512vbmi")))
static int
clean_bytes(const unsigned char *src, Py_ssize_t n, const Policy *p)
{
    __m512i lo = _mm512_loadu_si512(p->reject);
    __m512i hi = _mm512_loadu_si512(p->reject + 64);
    while (n >= 64) {
        __m512i x = _mm512_loadu_si512(src);
        __m512i bad = _mm512_permutex2var_epi8(lo, x, hi);
        if (_mm512_test_epi8_mask(bad, bad) & ~_mm512_movepi8_mask(x)) {
            return 0;
        }
        src += 64;
        n -= 64;
    }
    while (n--) {
        unsigned char c = *src++;
        if (c < 128 && p->reject[c]) {
            return 0;
        }
    }
    return 1;
}
#endif

static int
clean_text(PyObject *text, const Policy *p)
{
#ifdef VECTOR_COPY
    if (have_lookup && PyUnicode_KIND(text) == 1 && PyUnicode_GET_LENGTH(text) >= 64) {
        return clean_bytes(PyUnicode_1BYTE_DATA(text),
                           PyUnicode_GET_LENGTH(text), p);
    }
#endif
    return text_ok(p, text);
}

static PyObject *
fast_scan(PyObject *self, PyObject *const *args, Py_ssize_t n)
{
    if (n != 2 || !is_policy(args[0]) || !PyUnicode_CheckExact(args[1])) {
        PyErr_SetString(PyExc_TypeError, "expected policy and exact str");
        return NULL;
    }
    Policy p;
    memcpy(&p, PyBytes_AS_STRING(PyCFunction_GET_SELF(args[0])), sizeof(p));
    PyObject *text = args[1];
    return PyBool_FromLong(clean_text(text, &p));
}

static inline void
collect_part(Alphabet *a, PyObject *s, PyObject *out, Py_ssize_t pos, int vector)
{
    Py_ssize_t n = PyUnicode_GET_LENGTH(s), i = 0;
    const void *src = PyUnicode_DATA(s);
    int sk = PyUnicode_KIND(s);
    void *dst = out ? PyUnicode_DATA(out) : NULL;
    int dk = out ? PyUnicode_KIND(out) : 0;
#ifdef VECTOR_COPY
    if (vector && have_shifts && sk == 1 && dk <= 1 && n >= 64) {
        i = n - n % 8;
        include_chars(a, collect_bytes(src, dst ? (unsigned char *)dst + pos : NULL, i));
    }
#endif
    for (; i < n; i++) {
        Py_UCS4 c = PyUnicode_READ(sk, src, i);
        if (dst) {
            PyUnicode_WRITE(dk, dst, pos+i, c);
        }
        add_char(a, c);
    }
}

#include "mask/collect.h"

static inline void
emit_part(Alphabet *a, PyObject *s, PyObject *out, Py_ssize_t pos, int vector,
          const Policy *test, int *ok, Checks *checks)
{
    if (checks) {
        lookup_part(checks, s, out, pos);
        return;
    }
#ifdef VECTOR_COPY
    if (test && have_lookup && PyUnicode_KIND(out) == 1 && PyUnicode_GET_LENGTH(s) >= 64) {
        *ok &= copy_clean(PyUnicode_1BYTE_DATA(s), PyUnicode_1BYTE_DATA(out)+pos,
                          PyUnicode_GET_LENGTH(s), test);
        return;
    }
#endif
    collect_part(a, s, out, pos, vector);
}

static PyObject *
copy_join(PyObject *sep, PyObject *parts, Alphabet *a, int vector,
          const Policy *test, int *ok, Checks *checks)
{
    Py_ssize_t count = PyTuple_GET_SIZE(parts);
    Py_ssize_t gap = PyUnicode_GET_LENGTH(sep);
    Py_ssize_t length = 0;
    Py_UCS4 limit = 127;
    if (count > 1) {
        if (gap > PY_SSIZE_T_MAX / (count - 1)) {
            goto overflow;
        }
        length = gap * (count - 1);
        limit = PyUnicode_MAX_CHAR_VALUE(sep);
    }
    for (Py_ssize_t i = 0; i < count; i++) {
        PyObject *s = PyTuple_GET_ITEM(parts, i);
        if (PyUnicode_GET_LENGTH(s) > PY_SSIZE_T_MAX - length) {
            goto overflow;
        }
        length += PyUnicode_GET_LENGTH(s);
        limit = Py_MAX(limit, PyUnicode_MAX_CHAR_VALUE(s));
    }
    if (count <= 1 || !length) {
        PyObject *s = count ? Py_NewRef(PyTuple_GET_ITEM(parts, 0)) : PyUnicode_New(0, 0);
        if (s && checks) {
            lookup_part(checks, s, NULL, 0);
        }
        else if (s) {
            collect_part(a, s, NULL, 0, vector);
        }
        return s;
    }
    PyObject *out = PyUnicode_New(length, limit);
    if (!out) {
        return NULL;
    }
    Py_ssize_t pos = 0;
    for (Py_ssize_t i = 0; i < count; i++) {
        if (i && gap) {
            emit_part(a, sep, out, pos, vector, test, ok, checks);
            pos += gap;
        }
        PyObject *s = PyTuple_GET_ITEM(parts, i);
        emit_part(a, s, out, pos, vector, test, ok, checks);
        pos += PyUnicode_GET_LENGTH(s);
    }
    assert(pos == length);
    return out;
overflow:
    PyErr_SetString(PyExc_OverflowError, "join result is too long");
    return NULL;
}

/* Restrict fusion to a few one-byte pieces with one long run.
   Bound dispatch work even when joining many small values. */
static int
prefer_copy(PyObject *sep, PyObject *parts)
{
#ifdef VECTOR_COPY
    Py_ssize_t count = PyTuple_GET_SIZE(parts);
    if (have_lookup && count >= 2 && count <= 3 && PyUnicode_KIND(sep) == 1) {
        Py_ssize_t longest = PyUnicode_GET_LENGTH(sep);
        for (Py_ssize_t i = 0; i < count; i++) {
            PyObject *part = PyTuple_GET_ITEM(parts, i);
            if (PyUnicode_KIND(part) != 1) {
                return 0;
            }
            longest = Py_MAX(longest, PyUnicode_GET_LENGTH(part));
        }
        return longest >= 2048;
    }
#endif
    return 0;
}

static PyObject *
string_parts(PyObject *fields)
{
    Py_ssize_t count = PyTuple_GET_SIZE(fields);
    PyObject *parts = PyTuple_New(count);
    if (!parts) {
        return NULL;
    }
    for (Py_ssize_t i = 0; i < count; i++) {
        PyObject *s = PyObject_Str(PyTuple_GET_ITEM(fields, i));
        if (!s) {
            Py_DECREF(parts);
            return NULL;
        }
        /* Match join's exact string result even for a one-element subclass. */
        if (!PyUnicode_CheckExact(s)) {
            Py_SETREF(s, PyUnicode_FromObject(s));
            if (!s) {
                Py_DECREF(parts);
                return NULL;
            }
        }
        PyTuple_SET_ITEM(parts, i, s);
    }
    return parts;
}

enum CopyMode { FUSE, SEPARATE, PORTABLE, ONE_POLICY, ADAPTIVE };

static PyObject *
completed(PyObject *const *args, Py_ssize_t n, enum CopyMode mode)
{
    Policy p;
    int ok = 1;
    if (mode == ONE_POLICY || mode == ADAPTIVE) {
        if (n != 3 || !is_policy(args[2])) {
            PyErr_SetString(PyExc_TypeError, "expected separator, tuple and policy");
            return NULL;
        }
        memcpy(&p, PyBytes_AS_STRING(PyCFunction_GET_SELF(args[2])), sizeof(p));
        n--;
    }
    if (!valid_inputs(args, n)) {
        return NULL;
    }
    PyObject *parts = string_parts(args[1]);
    if (!parts) {
        return NULL;
    }
    Alphabet a = {0};
    PyObject *result;
    if (mode == ADAPTIVE && !prefer_copy(args[0], parts)) {
        result = PyUnicode_Join(args[0], parts);
        Py_DECREF(parts);
        if (!result) {
            return NULL;
        }
        PyObject *pair = PyTuple_Pack(2, clean_text(result, &p) ? Py_True : Py_False, result);
        Py_DECREF(result);
        return pair;
    }
    if (mode == ADAPTIVE) {
        mode = ONE_POLICY;
    }
    if (mode == SEPARATE) {
        result = PyUnicode_Join(args[0], parts);
        if (result) {
            collect_part(&a, result, NULL, 0, 1);
        }
    }
    else {
        result = copy_join(args[0], parts, &a, mode != PORTABLE,
                           mode == ONE_POLICY ? &p : NULL, &ok, NULL);
    }
    Py_DECREF(parts);
    if (!result) {
        return NULL;
    }
    if (mode == ONE_POLICY) {
        ok = ok && disjoint(a, p.forbidden);
        PyObject *pair = PyTuple_Pack(2, ok ? Py_True : Py_False, result);
        Py_DECREF(result);
        return pair;
    }
    Plan *plan = PyObject_New(Plan, &PlanType);
    if (!plan) {
        Py_DECREF(result);
        return NULL;
    }
    plan->result = result;
    plan->possible = a;
    plan->sep = NULL;
    plan->fields = NULL;
    plan->depth = 1;
    return (PyObject *)plan;
}

#define PRODUCER(name, mode) \
static PyObject *name(PyObject *self, PyObject *const *args, Py_ssize_t n) \
{ return completed(args, n, mode); }
PRODUCER(fused, FUSE)
PRODUCER(one_policy, ONE_POLICY)
PRODUCER(adaptive, ADAPTIVE)
PRODUCER(separate, SEPARATE)
PRODUCER(portable, PORTABLE)
#undef PRODUCER
