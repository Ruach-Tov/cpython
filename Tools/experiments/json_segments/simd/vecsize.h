#include <immintrin.h>
#define VEC __attribute__((target("avx512f,avx512bw,avx512vl,avx512vbmi2,bmi2,popcnt")))
static VEC inline void classify(__m512i x, int ascii, uint64_t *s, uint64_t *h) {
    uint64_t low = _mm512_cmplt_epu8_mask(x,_mm512_set1_epi8(32));
    uint64_t high = ascii ? _mm512_cmpge_epu8_mask(x,_mm512_set1_epi8(127)) : 0;
    uint64_t named = _mm512_cmplt_epu8_mask(_mm512_sub_epi8(x,_mm512_set1_epi8(8)),_mm512_set1_epi8(6)) &
                     ~_mm512_cmpeq_epi8_mask(x,_mm512_set1_epi8(11));
    *s = named | _mm512_cmpeq_epi8_mask(x,_mm512_set1_epi8(34)) | _mm512_cmpeq_epi8_mask(x,_mm512_set1_epi8(92));
    *h = (low & ~named) | high;
}
static VEC Py_ssize_t vsize(JSONWriter *w,const uint8_t *p,Py_ssize_t n,int ascii) {
    Py_ssize_t total=n+2;
    PLAN_INIT
    for(Py_ssize_t i=0;i<n;i+=64) {
        __m512i x = n-i>=64 ? _mm512_loadu_si512(p+i) :
            _mm512_mask_loadu_epi8(_mm512_set1_epi8(65), (1ULL<<(n-i))-1,p+i);
        uint64_t s,h;
        classify(x,ascii,&s,&h);
        PLAN_SAVE
        total += _mm_popcnt_u64(s) + 5*_mm_popcnt_u64(h);
    }
    return total;
}
