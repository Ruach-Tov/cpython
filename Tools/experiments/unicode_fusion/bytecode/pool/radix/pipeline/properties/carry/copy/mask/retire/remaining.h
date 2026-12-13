/* Called with complete blocks and at least one unsatisfied rule.
   A single remaining ASCII byte needs only equality, no permutation. */
__attribute__((target("avx512f,avx512bw,avx512vbmi")))
static unsigned
remaining_blocks(const unsigned char *src, unsigned char *dst, Py_ssize_t n,
                 const Checks *checks)
{
    unsigned needed = checks->active & ~checks->hits;
    unsigned hits = 0;
    __m512i lo = _mm512_loadu_si512(checks->table);
    __m512i hi = _mm512_loadu_si512(checks->table + 64);
    while (n) {
        if ((needed & (needed - 1)) == 0) {
            unsigned char c = checks->table[128 + __builtin_ctz(needed)];
            if (c < 128) {
                if (!dst) {
                    return hits | (memchr(src, c, n) ? needed : 0);
                }
                __m512i target = _mm512_set1_epi8(c);
                while (n) {
                    __m512i x = _mm512_loadu_si512(src);
                    _mm512_storeu_si512(dst, x);
                    src += 64;
                    dst += 64;
                    n -= 64;
                    if (_mm512_cmpeq_epi8_mask(x, target)) {
                        memcpy(dst, src, n);
                        return hits | needed;
                    }
                }
                return hits;
            }
        }
        __m512i pending = _mm512_set1_epi8((char)needed);
        /* Re-enter the outer loop only when a new bit is satisfied. */
        do {
            __m512i x = _mm512_loadu_si512(src);
            if (dst) {
                _mm512_storeu_si512(dst, x);
                dst += 64;
            }
            src += 64;
            n -= 64;
            __m512i bits = _mm512_maskz_permutex2var_epi8(
                ~_mm512_movepi8_mask(x), lo, x, hi);
            if (_mm512_test_epi8_mask(bits, pending)) {
                hits |= reduce_flags(bits);
                needed &= ~hits;
                if (!needed) {
                    if (dst) {
                        memcpy(dst, src, n);
                    }
                    return hits;
                }
                break;
            }
            if (checks->retire == 1) {
                /* Probe only until the first block with no progress. */
                return hits | lookup_blocks(src, dst, n, checks->table, needed);
            }
        } while (n);
    }
    return hits;
}
