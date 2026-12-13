/* Diagnostic build only. All substitutions require a verified plain batch.
   mode 0: original; 1: reuse original sizing proof; 2: JSON-only probe
   twice; 3: JSON-only probe once; 4: also reuse adjacent identities. */
#include <time.h>
int probe_mode;
uint64_t stage_ns[4];
static uint64_t stamp(void)
{
    struct timespec ts;
    clock_gettime(CLOCK_THREAD_CPUTIME_ID,&ts);
    return (uint64_t)ts.tv_sec*1000000000 + ts.tv_nsec;
}

static VEC int
plain_json(const unsigned char *p, Py_ssize_t n)
{
    Py_ssize_t i = 0;
    for (; n-i >= 64; i+=64) {
        __m512i v = _mm512_loadu_si512(p+i);
        __mmask64 low = _mm512_cmplt_epu8_mask(v,_mm512_set1_epi8(32));
        __mmask64 quote = _mm512_cmpeq_epi8_mask(v,_mm512_set1_epi8(34));
        __mmask64 slash = _mm512_cmpeq_epi8_mask(v,_mm512_set1_epi8(92));
        if (low | quote | slash) return 0;
    }
    for (;i<n;i++)
        if (p[i] < 32 || p[i] == 34 || p[i] == 92) return 0;
    return 1;
}

/* Commit only if the whole batch passed. The immutable tuple owns all
   exact str references for both walks. No source pointers survive the call. */
static int
plain_batch(PyObject *items, int mode, Py_ssize_t *total)
{
    PyObject *previous = NULL;
    Py_ssize_t length = 0;
    for (Py_ssize_t i=0; i<PyTuple_GET_SIZE(items); i++) {
        PyObject *s = PyTuple_GET_ITEM(items,i);
        if (!PyUnicode_CheckExact(s) || !PyUnicode_IS_ASCII(s)) return 0;
        Py_ssize_t n = PyUnicode_GET_LENGTH(s)-2;
        if (n<=0) continue;
        if (n > PY_SSIZE_T_MAX-length) return 0;
        if (mode != 1 && (mode != 4 || s != previous) &&
            !plain_json(PyUnicode_1BYTE_DATA(s)+1,n)) return 0;
        previous = s;
        length += n;
    }
    *total = length;
    return 1;
}
static int
copy_batch(Transform *t, PyObject *items)
{
    for (Py_ssize_t i=0; i<PyTuple_GET_SIZE(items); i++) {
        PyObject *s = PyTuple_GET_ITEM(items,i);
        Py_ssize_t n = PyUnicode_GET_LENGTH(s)-2;
        if (n>0 && !put_ascii(t,(const char *)PyUnicode_DATA(s)+1,n)) return 0;
    }
    return 1;
}
