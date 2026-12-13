/* Each table entry has one bit per consumer whose ASCII trigger set
   contains that character. The accumulator belongs to one invocation. */
typedef struct {
    const unsigned char *table;
    unsigned hits;
    unsigned active;
    int retire;
} Checks;

#include "dispatch/compile.h"

#ifdef VECTOR_COPY
__attribute__((target("avx512f,avx512bw,avx512vbmi")))
static inline unsigned
reduce_flags(__m512i flags)
{
    uint32_t mask = (uint32_t)_mm512_reduce_or_epi32(flags);
    mask |= mask >> 16;
    return (mask | (mask >> 8)) & 255;
}

__attribute__((target("avx512f,avx512bw,avx512vbmi")))
static unsigned
lookup_blocks(const unsigned char *src, unsigned char *dst, Py_ssize_t n,
              const unsigned char *table, unsigned needed)
{
    __m512i lo = _mm512_loadu_si512(table);
    __m512i hi = _mm512_loadu_si512(table + 64);
    __m512i flags = _mm512_setzero_si512();
    Py_ssize_t i = 0;
    /* On long runs, check the first block once. No per-block branch
       in the main loop. Earlier pieces may already cover some bits. */
    if (n >= 2048) {
        __m512i x = _mm512_loadu_si512(src);
        if (dst) {
            _mm512_storeu_si512(dst, x);
        }
        flags = _mm512_maskz_permutex2var_epi8(~_mm512_movepi8_mask(x), lo, x, hi);
        if (_mm512_test_epi8_mask(flags, flags) &&
            (reduce_flags(flags) & needed) == needed) {
            if (dst) {
                memcpy(dst + 64, src + 64, n - 64);
            }
            return needed;
        }
        i = 64;
    }
    for (; i < n; i += 64) {
        __m512i x = _mm512_loadu_si512(src + i);
        if (dst) {
            _mm512_storeu_si512(dst + i, x);
        }
        /* Permutation uses only seven bits. Mask Latin-1 before OR. */
        __m512i bits = _mm512_maskz_permutex2var_epi8(
            ~_mm512_movepi8_mask(x), lo, x, hi);
        flags = _mm512_or_si512(flags, bits);
    }
    return reduce_flags(flags);
}

#include "retire/remaining.h"
#include "dispatch/execute.h"
#endif

static inline void
lookup_part(Checks *checks, PyObject *s, PyObject *out, Py_ssize_t pos)
{
    Py_ssize_t n = PyUnicode_GET_LENGTH(s), i = 0;
    int sk = PyUnicode_KIND(s), dk = out ? PyUnicode_KIND(out) : 0;
    const void *src = PyUnicode_DATA(s);
    void *dst = out ? PyUnicode_DATA(out) : NULL;
    if (checks->hits == checks->active && sk == dk) {
        memcpy((char *)dst + pos * dk, src, (size_t)n * sk);
        return;
    }
#ifdef VECTOR_COPY
    if (have_lookup && sk == 1 && dk <= 1 && n >= 64) {
        i = n - n % 64;
        unsigned char *target = dst ? (unsigned char *)dst + pos : NULL;
        if (checks->retire == 3 && i >= 256) {
            checks->hits |= dispatch_blocks(src, target, i, checks);
        }
        else if (checks->retire && i >= 256) {
            checks->hits |= remaining_blocks(src, target, i, checks);
        }
        else {
            checks->hits |= lookup_blocks(src, target, i, checks->table,
                                          checks->active & ~checks->hits);
        }
    }
#endif
    unsigned hits = checks->hits;
    for (; i < n; i++) {
        Py_UCS4 c = PyUnicode_READ(sk, src, i);
        if (dst) {
            PyUnicode_WRITE(dk, dst, pos+i, c);
        }
        if (c < 128) {
            hits |= checks->table[c];
        }
    }
    checks->hits = hits;
}
