/* Enable a new kernel only at a change of state. Loads are complete
   64-byte blocks. The ordinary scalar tail still handles every policy. */
__attribute__((target("avx512f,avx512bw,avx512vbmi")))
static unsigned
dispatch_blocks(const unsigned char *src, unsigned char *dst, Py_ssize_t n,
                const Checks *checks)
{
    const unsigned char *table = checks->table;
    unsigned hits = checks->hits;
    while (n) {
        unsigned mask = checks->active & ~hits;
        const unsigned char *e = entry_for(table, mask);
        int op = e[0];
        assert(op != UNREACHABLE);
        if (op == DONE) {
            if (dst) {
                memcpy(dst, src, n);
            }
            break;
        }
        unsigned a = e[1], b = e[2];
        if (op == BYTE_MATCH && !dst) {
            if (memchr(src, a, n)) {
                hits |= table[a];
            }
            break;
        }
        /* Bound unproductive range/pair searches. A packed batch can
           amortize the progress check over a much longer quiet suffix. */
        Py_ssize_t stop = n > 512 ? n - 512 : 0;
        if (op == BYTE_MATCH || op == RANGE_MATCH) {
            __m512i start = _mm512_set1_epi8((char)a);
            __m512i span = _mm512_set1_epi8((char)(b-a));
            do {
                __m512i x = _mm512_loadu_si512(src);
                if (dst) {
                    _mm512_storeu_si512(dst, x);
                    dst += 64;
                }
                src += 64;
                n -= 64;
                /* Unsigned subtraction wraps below start. Since all
                   endpoints are ASCII, Latin-1 never falls in the range. */
                if (_mm512_cmple_epu8_mask(_mm512_sub_epi8(x, start), span)) {
                    hits |= table[a];
                    break;
                }
            } while (n > stop);
        }
        else if (op == PAIR_MATCH) {
            __m512i x0 = _mm512_set1_epi8((char)a);
            __m512i x1 = _mm512_set1_epi8((char)b);
            do {
                __m512i x = _mm512_loadu_si512(src);
                if (dst) {
                    _mm512_storeu_si512(dst, x);
                    dst += 64;
                }
                src += 64;
                n -= 64;
                __mmask64 m0 = _mm512_cmpeq_epi8_mask(x, x0);
                __mmask64 m1 = _mm512_cmpeq_epi8_mask(x, x1);
                if (m0 | m1) {
                    hits |= (m0 ? table[a] : 0) | (m1 ? table[b] : 0);
                    break;
                }
            } while (n > stop);
        }
        if (n && (checks->active & ~hits) == mask) {
            __m512i lo = _mm512_loadu_si512(table);
            __m512i hi = _mm512_loadu_si512(table + 64);
            __m512i pending = _mm512_set1_epi8((char)mask);
            /* Probe immediately after a transition. While nothing changes,
               accumulate up to 16 blocks between checks. OR is associative. */
            Py_ssize_t chunk = op == PACKED ? 64 : Py_MIN(n, 1024);
            do {
                __m512i flags = _mm512_setzero_si512();
                for (Py_ssize_t i = 0; i < chunk; i += 64) {
                    __m512i x = _mm512_loadu_si512(src+i);
                    if (dst) {
                        _mm512_storeu_si512(dst+i, x);
                    }
                    __m512i bits = _mm512_maskz_permutex2var_epi8(
                        ~_mm512_movepi8_mask(x), lo, x, hi);
                    flags = _mm512_or_si512(flags, bits);
                }
                src += chunk;
                if (dst) {
                    dst += chunk;
                }
                n -= chunk;
                if (_mm512_test_epi8_mask(flags, pending)) {
                    hits |= reduce_flags(flags);
                    break;
                }
                chunk = Py_MIN(n, 1024);
            } while (n);
        }
    }
    return hits;
}
