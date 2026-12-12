// Eight binary64 values at a time. Reuse the sizing kernel, powers and tail.
#include "vectorwidth.c"
#pragma GCC push_options
#pragma GCC target("avx512f,avx512dq,avx512cd,avx512ifma,avx512bw,avx512vl")

typedef struct { U8 coefficient, digits, exponent; } Dec8;

static inline Dec8 decimal8(U8 bits)
{
    U8 zero=splat(0), one=splat(1), hidden=one<<52;
    U8 biased=(bits>>52)&2047, frac=bits&(hidden-1);
    U8 m=frac|choose(eq(biased,zero),zero,hidden);
    // Exact multiples of 1/256 with at most 15 significant digits.
    U8 shift=splat(1067)-biased;
    U8 units=(U8)_mm512_srlv_epi64((__m512i)m,(__m512i)shift);
    __mmask8 dyadic=lt(shift,splat(53)) & lt(units,splat(2560000000ULL)) &
        eq(m,(U8)_mm512_sllv_epi64((__m512i)units,(__m512i)shift));
    U8 coeff=zero, exponent=zero;
    if (dyadic) {
        static const uint64_t five[]={1,5,25,125,625,3125,15625,78125,390625};
        U8 low=units & (zero-units);
        U8 k=(U8)_mm512_lzcnt_epi64((__m512i)choose(lt(low,splat(256)),low,splat(256)))-55;
        k=choose(dyadic,k,zero);
        coeff=(units>>(splat(8)-k))*(U8)_mm512_i64gather_epi64((__m512i)k,five,8);
        exponent=zero-k;
        if (dyadic==255) return (Dec8){coeff,digits8(coeff),exponent};
    }
    __mmask8 narrow=lt(one,biased)&eq(frac,zero);
    __mmask8 inactive=dyadic|eq(biased,splat(2047))|eq(m,zero);
    U8 step=one+bit(narrow);
    U8 idx=choose(inactive,zero,biased-bit(~eq(biased,zero))-bit(narrow));
    U8 center=choose(inactive,splat(4),m*step*4);
    U8 offset=idx*sizeof(Scale);
    U8 high=(U8)_mm512_i64gather_epi64((__m512i)offset,&powers[0].high,1);
    U8 low=(U8)_mm512_i64gather_epi64((__m512i)offset,&powers[0].low,1);
    U8 q=(U8)_mm512_cvtepi32_epi64(_mm512_i64gather_epi32((__m512i)offset,&powers[0].exponent,1));
    U8 b=(low>>52)|(high<<12), c=high>>40;
    Bounds8 L=scale8(center-2,low,b,c), R=scale8(center+2*step,low,b,c);
    Bounds8 value=scale8(center,low,b,c);
    __mmask8 even=eq(m&one,zero);
    U8 lo=(L.floor>>2)+bit(~(eq(L.floor&splat(3),zero)&L.exact&even));
    U8 hi=(R.floor>>2)-bit(eq(R.floor&splat(3),zero)&R.exact&~even);
    // At each grid keep the truncated center, whether the discarded
    // fraction is nonzero, and which side of halfway it is on.
    U8 v=value.floor>>2, rem=value.floor&splat(3);
    __mmask8 sticky=~(eq(rem,zero)&value.exact);
    __mmask8 up=lt(splat(2),rem) | (eq(rem,splat(2)) & (~value.exact | ~eq(v&one,zero)));
    int pass=0;
    for (;;) {
        U8 nextlo=(lo+9)/10, nexthi=hi/10;
        __mmask8 keep=~lt(nexthi,nextlo);
        if (!keep) break;
        // Skip twelve positions for short decimals such as cents.
        // Try this only on the second pass, rare for random data.
        int jump=0;
        if (pass++==1) {
            U8 lower=(lo+999999999999ULL)/1000000000000ULL;
            U8 upper=hi/1000000000000ULL;
            __mmask8 can=~lt(upper,lower);
            if (can) {
                keep=can;
                nextlo=lower;
                nexthi=upper;
                jump=1;
            }
        }
        U8 next=jump ? v/1000000000000ULL : v/10;
        U8 divisor=splat(jump ? 1000000000000ULL : 10);
        U8 last=v-next*divisor, half=divisor>>1;
        __mmask8 round=lt(half,last) | (eq(last,half) & (sticky|~eq(next&one,zero)));
        up=(keep&round)|(~keep&up);
        sticky|=keep&~eq(last,zero);
        v=choose(keep,next,v);
        lo=choose(keep,nextlo,lo);
        hi=choose(keep,nexthi,hi);
        q+=bit(keep)*(jump ? 12 : 1);
    }
    v+=bit(up);
    v=choose(lt(v,lo),lo,choose(lt(hi,v),hi,v));
    coeff=choose(inactive,coeff,v);
    return (Dec8){coeff,digits8(coeff),choose(inactive,exponent,q)};
}

// Eight zero-padded eight-digit groups, each in its own little-endian lane.
static inline U8 ascii8(U8 v)
{
    typedef uint32_t U16 __attribute__((vector_size(64)));
    typedef uint16_t U32 __attribute__((vector_size(64)));
    U8 high=v/10000;
    U16 four=(U16)(high|((v-high*10000)<<32));
    U16 h=four/100;
    U32 pairs=(U32)(h|((four-h*100)<<16));
    U32 tens=pairs/10;
    return (U8)(tens|((pairs-tens*10)<<8))+splat(UINT64_C(0x3030303030303030));
}

// Up to 17 digits. Only the selected bytes may be read or written.
static inline void copy_digits(char *out,const char *src,int n)
{
    __mmask32 mask=(1u<<n)-1;
    _mm256_mask_storeu_epi8(out,mask,_mm256_maskz_loadu_epi8(mask,src));
}
static inline char *separator(char *out,const char *sep,size_t n)
{
    if (n==2) memcpy(out,sep,2);
    else if (n==1) *out=*sep;
    else memcpy(out,sep,n);
    return out+n;
}

static inline char *spell(char *out,const char *digits,int len,int q)
{
    int point=len+q, exp=point-1;
    if (exp < -4 || exp >= 16) {
        *out++=*digits++;
        if (len>1) {
            *out++='.';
            copy_digits(out,digits,len-1);
            out+=len-1;
        }
        *out++='e';
        *out++=exp<0 ? '-' : '+';
        unsigned mag=exp<0 ? -exp : exp;
        if (mag>=100) *out++='0'+mag/100;
        *out++='0'+(mag/10)%10;
        *out++='0'+mag%10;
    }
    else if (point<=0) {
        *out++='0'; *out++='.';
        memset(out,'0',-point); out-=point;
        copy_digits(out,digits,len); out+=len;
    }
    else if (point>=len) {
        copy_digits(out,digits,len);
        if (point>len) memset(out+len,'0',point-len);
        memcpy(out+point,".0",2);
        out+=point+2;
    }
    else {
        copy_digits(out,digits,point);
        out[point]='.';
        copy_digits(out+point+1,digits+point,len-point);
        out+=len+1;
    }
    return out;
}

static inline char *batch8(U8 bits,char *out,const char *sep,size_t nsep)
{
    Dec8 d=decimal8(bits);
    // Short fixed spellings fit in one digit group. Shift the bytes in
    // registers and store only the digits before and after the point.
    if (lt(d.coefficient,splat(100000000))==255 &&
        lt(d.exponent+splat(8),splat(9))==255 &&
        lt(d.digits+d.exponent-1,splat(8))==255 &&
        lt((bits>>52)&2047,splat(2047))==255) {
        U8 digits=ascii8(d.coefficient)>>((splat(8)-d.digits)*8);
        for (int j=0;j<8;j++) {
            if (j) out=separator(out,sep,nsep);
            if (bits[j]>>63) *out++='-';
            int len=(int)d.digits[j];
            int fraction=-(int)d.exponent[j], point=len-fraction;
            uint64_t word=digits[j];
            _mm_mask_storeu_epi8(out,(1u<<point)-1,_mm_cvtsi64_si128(word));
            out+=point;
            *out++='.';
            if (!fraction) *out++='0';
            else {
                _mm_mask_storeu_epi8(out,(1u<<fraction)-1,_mm_cvtsi64_si128(word>>(8*point)));
                out+=fraction;
            }
        }
        return out;
    }
    U8 high=d.coefficient/100000000, first=high/100000000;
    U8 mid=ascii8(high-first*100000000), last=ascii8(d.coefficient-high*100000000);
    for (int j=0;j<8;j++) {
        if (j) {out=separator(out,sep,nsep);}
        uint64_t u=bits[j];
        if (((u>>52)&2047)==2047) {
            double x;
            memcpy(&x,&u,8);
            out+=json_decimal(x,out);
            continue;
        }
        if (u>>63) *out++='-';
        char text[17];
        text[0]='0'+first[j];
        memcpy(text+1,&mid[j],8);
        memcpy(text+9,&last[j],8);
        int len=(int)d.digits[j];
        out=spell(out,text+17-len,len,(int)d.exponent[j]);
    }
    return out;
}

size_t emit_objects(PyObject **items,Py_ssize_t n,char *out,const char *sep,size_t nsep)
{
    char *start=out;
    for (Py_ssize_t i=0;i<n;) {
        if (i) {out=separator(out,sep,nsep);}
        if (i+1<n && items[i]==items[i+1]) {
            int len=json_decimal(PyFloat_AS_DOUBLE(items[i]),out);
            char *prev=out;
            out+=len;
            while (++i<n && items[i]==items[i-1]) {
                out=separator(out,sep,nsep);
                memcpy(out,prev,len);out+=len;
            }
        }
        else if (n-i>=8) {
            double v[8];
            for (int j=0;j<8;j++) v[j]=PyFloat_AS_DOUBLE(items[i+j]);
            out=batch8((U8)_mm512_loadu_si512(v),out,sep,nsep);
            i+=8;
        }
        else {out+=json_decimal(PyFloat_AS_DOUBLE(items[i]),out);i++;}
    }
    return out-start;
}
#pragma GCC pop_options
