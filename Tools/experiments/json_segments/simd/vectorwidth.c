// Experimental AVX-512 binary64 sizing. Include the scalar implementation
// once so the two paths share the certified table and scalar emission.
#include "decimal_c.c"
#include <immintrin.h>
#pragma GCC push_options
#pragma GCC target("avx512f,avx512dq,avx512cd,avx512ifma")
typedef uint64_t U8 __attribute__((vector_size(64)));
typedef int64_t I8 __attribute__((vector_size(64)));
typedef struct { U8 floor; __mmask8 exact; } Bounds8;

static inline U8 splat(uint64_t n) { return (U8)_mm512_set1_epi64(n); }
static inline U8 choose(__mmask8 mask,U8 yes,U8 no)
{
    return (U8)_mm512_mask_blend_epi64(mask,(__m512i)no,(__m512i)yes);
}
static inline U8 bit(__mmask8 k) { return choose(k,splat(1),splat(0)); }
static inline __mmask8 eq(U8 a,U8 b)
{
    return _mm512_cmpeq_epi64_mask((__m512i)a,(__m512i)b);
}
static inline __mmask8 lt(U8 a,U8 b)
{
    return _mm512_cmplt_epu64_mask((__m512i)a,(__m512i)b);
}
static inline U8 madd_lo(U8 a,U8 x,U8 y)
{
    return (U8)_mm512_madd52lo_epu64((__m512i)a,(__m512i)x,(__m512i)y);
}
static inline U8 madd_hi(U8 a,U8 x,U8 y)
{
    return (U8)_mm512_madd52hi_epu64((__m512i)a,(__m512i)x,(__m512i)y);
}

// Multiply v (under 2^56) by three base-2^52 limbs. The top limb of
// the multiplier uses at most 24 bits, so its product with v>>52 fits
// in one limb. Normalize carries before extracting the high 60 bits.
static inline Bounds8 scale8(U8 v,U8 a,U8 b,U8 c)
{
    U8 mask=splat((UINT64_C(1)<<52)-1), top=v>>52;
    U8 l0=madd_lo(splat(0),v,a);
    U8 l1=madd_hi(splat(0),v,a);
    l1=madd_lo(madd_lo(l1,v,b),top,a);
    U8 l2=madd_hi(madd_hi(l1>>52,v,b),top,a);
    l2=madd_lo(madd_lo(l2,v,c),top,b);
    U8 l3=madd_hi(madd_hi(l2>>52,v,c),top,b);
    l3=madd_lo(l3,top,c);
    // As in scale(), exact iff the low 124 bits are <= v.
    U8 mid=l1 & mask;
    __mmask8 exact=eq(l2 & splat((1<<20)-1),splat(0)) &
        (lt(mid,top) | (eq(mid,top) & ~lt(v&mask,l0)));
    return (Bounds8){(l3<<32)|((l2&mask)>>20),exact};
}

static inline U8 digits8(U8 x)
{
    static const uint64_t ten[]={
        10,100,1000,10000,100000,1000000,10000000,100000000,
        1000000000,10000000000,100000000000,1000000000000,
        10000000000000,100000000000000,1000000000000000,
        10000000000000000,100000000000000000,1000000000000000000,
        UINT64_C(10000000000000000000)
    };
    // floor(log10(2^k)) for 0 <= k <= 63. One threshold comparison
    // resolves the possible extra digit. Zero has one digit.
    U8 k=splat(63)-(U8)_mm512_lzcnt_epi64((__m512i)(x|splat(1)));
    U8 j=(k*1233)>>12;
    U8 threshold=(U8)_mm512_i64gather_epi64((__m512i)j,ten,8);
    return j+1+bit(~lt(x,threshold));
}

static inline U8 widths8(U8 bits)
{
    const U8 zero=splat(0), one=splat(1), hidden=one<<52;
    U8 sign=bits>>63, biased=(bits>>52)&2047, frac=bits&(hidden-1);
    U8 m=frac|choose(eq(biased,zero),zero,hidden);
    // Exact multiples of 1/256 below 10^7. The number of fractional
    // places is the denominator's exponent after cancelling powers of 2.
    U8 shift=splat(1067)-biased;
    U8 units=(U8)_mm512_srlv_epi64((__m512i)m,(__m512i)shift);
    __mmask8 dyadic=lt(shift,splat(53)) & lt(units,splat(2560000000ULL)) &
        eq(m,(U8)_mm512_sllv_epi64((__m512i)units,(__m512i)shift));
    U8 fast=zero;
    if (dyadic) {
        U8 low=units & (zero-units);
        U8 places=(U8)_mm512_lzcnt_epi64((__m512i)choose(lt(low,splat(128)),low,splat(128)))-55;
        fast=sign+digits8(units>>8)+1+places;
        if (dyadic==255) return fast;
    }
    __mmask8 special=eq(biased,splat(2047));
    __mmask8 iszero=eq(m,zero);
    __mmask8 narrow=lt(one,biased)&eq(frac,zero);
    // Inactive lanes use benign values to avoid table overreads, zero
    // bounds and long coarsening loops while their peers finish.
    __mmask8 inactive=dyadic|special|iszero;
    U8 step=one+bit(narrow);
    U8 idx=biased-bit(~eq(biased,zero))-bit(narrow);
    idx=choose(inactive,zero,idx);
    U8 center=choose(inactive,splat(4),m*step*4);
    U8 offset=idx*sizeof(Scale);
    U8 high=(U8)_mm512_i64gather_epi64((__m512i)offset,&powers[0].high,1);
    U8 low=(U8)_mm512_i64gather_epi64((__m512i)offset,&powers[0].low,1);
    U8 q=(U8)_mm512_cvtepi32_epi64(_mm512_i64gather_epi32((__m512i)offset,&powers[0].exponent,1));
    U8 b=(low>>52)|(high<<12), c=high>>40;
    Bounds8 L=scale8(center-2,low,b,c), R=scale8(center+2*step,low,b,c);
    __mmask8 even=eq(m&one,zero);
    U8 lo=(L.floor>>2)+bit(~(eq(L.floor&splat(3),zero)&L.exact&even));
    U8 hi=(R.floor>>2)-bit(eq(R.floor&splat(3),zero)&R.exact&~even);
    // A lane stops once there is no multiple of ten left.
    for (;;) {
        U8 nextlo=(lo+9)/10, nexthi=hi/10;
        __mmask8 keep=~lt(nexthi,nextlo);
        if (!keep) break;
        lo=choose(keep,nextlo,lo);
        hi=choose(keep,nexthi,hi);
        q+=bit(keep);
    }
    U8 digits=digits8(lo), exp=q+digits-1;
    __mmask8 sci=~lt(exp+4,splat(20));
    U8 scientific=digits+bit(lt(one,digits))+4+bit(~lt(exp+99,splat(199)));
    U8 fixed=choose(lt(exp,splat(16)),digits+1+choose(lt(q,splat(16)),q+1,zero),
                    splat(2)-q);
    U8 result=sign+choose(sci,scientific,fixed);
    result=choose(dyadic,fast,result);
    result=choose(iszero,sign+3,result);
    return choose(special,choose(eq(frac,zero),sign+8,splat(3)),result);
}

// Direct test hook. Never load beyond the final element.
void check_widths(const double *x,uint64_t *out,size_t n)
{
    size_t i=0;
    for (;n-i>=8;i+=8)
        _mm512_storeu_si512(out+i,(__m512i)widths8((U8)_mm512_loadu_si512(x+i)));
    for (;i<n;i++) out[i]=json_decimal(x[i],NULL);
}

uint64_t sum_widths(const double *values, size_t n)
{
    U8 sum=splat(0);
    size_t i=0;
    for (;n-i>=8;i+=8)
        sum+=widths8((U8)_mm512_loadu_si512(values+i));
    uint64_t total=_mm512_reduce_add_epi64((__m512i)sum);
    for (;i<n;i++) total+=json_decimal(values[i],NULL);
    return total;
}
#pragma GCC pop_options

// Pure scalar control for the contiguous-buffer benchmark.
uint64_t scalar_sum(const double *values, size_t n)
{
    uint64_t total=0;
    for (size_t i=0;i<n;i++) total+=json_decimal(values[i],NULL);
    return total;
}

#include "Python.h"
#pragma GCC push_options
#pragma GCC target("avx512f,avx512dq,avx512cd,avx512ifma")
// Inputs were preflighted as exact floats. This function only supplies
// the aggregate width for RUN_FLOAT. Scalar emission stays unchanged.
uint64_t object_widths(PyObject **items, Py_ssize_t n)
{
    U8 sum=splat(0);
    Py_ssize_t i=0;
    uint64_t total=0;
    while (n-i>=8) {
        if (items[i]==items[i+1]) {
            Py_ssize_t first=i;
            do { i++; } while (i<n && items[i]==items[first]);
            total+=(uint64_t)(i-first)*json_decimal(PyFloat_AS_DOUBLE(items[first]),NULL);
            continue;
        }
        double values[8];
        for (int j=0;j<8;j++) values[j]=PyFloat_AS_DOUBLE(items[i+j]);
        sum+=widths8((U8)_mm512_loadu_si512(values));
        i+=8;
    }
    total+=_mm512_reduce_add_epi64((__m512i)sum);
    for (;i<n;i++) total+=json_decimal(PyFloat_AS_DOUBLE(items[i]),NULL);
    return total;
}
#pragma GCC pop_options
