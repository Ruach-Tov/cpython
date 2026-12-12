// Shortest round-trip binary64 for Python JSON. C11. No locale or heap.
// Generate the scaled powers with decimalpowers.py before compiling.
#include <stdint.h>
#include <string.h>
#include <float.h>
#include <limits.h>
#include <assert.h>
_Static_assert(sizeof(double)==8 && CHAR_BIT==8 && FLT_RADIX==2 &&
               DBL_MANT_DIG==53 && DBL_MAX_EXP==1024 && DBL_MIN_EXP == -1021,
               "requires IEEE binary64");

typedef struct { uint64_t high, low; int exponent; } Scale;
static const Scale powers[] = {
#include "decimalpowers.inc"
};

typedef struct { uint64_t high, low; } Product;
static inline Product multiply(uint64_t a, uint64_t b)
{
#if defined(__SIZEOF_INT128__) && !defined(PORTABLE_MULTIPLY)
    __uint128_t p = (__uint128_t)a*b;
    return (Product){(uint64_t)(p>>64),(uint64_t)p};
#else
    // Four 32-bit products. All carries fit in uint64_t.
    uint64_t a0=(uint32_t)a, a1=a>>32, b0=(uint32_t)b, b1=b>>32;
    uint64_t base=a0*b0, left=a1*b0+(base>>32);
    uint64_t right=a0*b1+(uint32_t)left;
    return (Product){a1*b1+(left>>32)+(right>>32),
                     (right<<32)|(uint32_t)base};
#endif
}

typedef struct { uint64_t floor; int exact; } Scaled;
static inline Scaled scale(uint64_t v, const Scale *s)
{
    Product a=multiply(v,s->low), b=multiply(v,s->high);
    uint64_t middle=b.low+a.high;
    uint64_t high=b.high+(middle < b.low);
    // The table certifies floor via M and ceil via M-1. They agree
    // precisely when the remainder of v*M modulo 2^124 is <= v.
    int exact=(middle & ((UINT64_C(1)<<60)-1))==0 && a.low<=v;
    return (Scaled){(high<<4)|(middle>>60),exact};
}

typedef struct { uint64_t coefficient; int exponent; } Decimal;

static Decimal shortest(uint64_t m, int e, int narrow, int sizing)
{
    // The binary spacing is 2^e, except below a normal power of two.
    // Choose a decimal grid no coarser than the smaller spacing.
    const Scale *s=&powers[e+1074-narrow];
    uint64_t step=narrow ? 2 : 1;
    uint64_t center=4*m*step;
    Scaled left=scale(center-(narrow ? 1 : 2)*step,s);
    Scaled right=scale(center+2*step,s);

    // Divide by four. A midpoint belongs to an even significand.
    uint64_t lo=(left.floor>>2)+((left.floor&3) || !left.exact || (m&1));
    uint64_t hi=(right.floor>>2)-(!(right.floor&3) && right.exact && (m&1));
    assert(lo<=hi);
    uint64_t divisor=1;
    int exponent=s->exponent;
    // Coarsen until the next grid would contain no candidate.
    while ((lo+9)/10 <= hi/10) {
        lo=(lo+9)/10;
        hi/=10;
        divisor*=10;
        exponent++;
    }
    // All remaining coefficients have the same digit count. Crossing a
    // power of ten would have allowed one more coarsening step.
    if (sizing || lo == hi) return (Decimal){lo,exponent};
    Scaled value=scale(center,s);
    // Round once at the final precision, with ties to even, then
    // constrain to the allowable interval (asymmetric at powers of two).
    uint64_t unit=4*divisor;
    uint64_t nearest = divisor==1 ? value.floor/4 :
                       divisor==10 ? value.floor/40 :
                       divisor==100 ? value.floor/400 : value.floor/unit;
    uint64_t rem=value.floor-nearest*unit;
    if (rem>unit/2 || (rem==unit/2 && (!value.exact || (nearest&1)))) nearest++;
    if (nearest<lo) nearest=lo;
    if (nearest>hi) nearest=hi;
    return (Decimal){nearest,exponent};
}

static int digit_count(uint64_t v)
{
    int n=1;
    if (v>=UINT64_C(10000000000000000)) { n+=16; v/=UINT64_C(10000000000000000); }
    if (v>=100000000) { n+=8; v/=100000000; }
    if (v>=10000) { n+=4; v/=10000; }
    if (v>=100) { n+=2; v/=100; }
    return n+(v>=10);
}

static void write_digits(char *end,uint64_t v)
{
    static const char pairs[] =
        "00010203040506070809101112131415161718192021222324"
        "25262728293031323334353637383940414243444546474849"
        "50515253545556575859606162636465666768697071727374"
        "75767778798081828384858687888990919293949596979899";
    while (v>=100) {
        end-=2;
        memcpy(end,pairs+2*(v%100),2);
        v/=100;
    }
    if (v<10) end[-1]=(char)('0'+v);
    else memcpy(end-2,pairs+2*v,2);
}

static int layout(Decimal d,char *out)
{
    int digits=digit_count(d.coefficient);
    int point=digits+d.exponent, exp=point-1;
    int scientific=exp < -4 || exp >= 16;
    int mag=exp<0 ? -exp : exp;
    int width=scientific ? digits+(digits>1)+4+(mag>=100) :
              point<=0 ? 2-point+digits : point>=digits ? point+2 : digits+1;
    if (!out) return width;
    if (scientific) {
        if (digits>1) {
            write_digits(out+digits+1,d.coefficient);
            out[0]=out[1]; out[1]='.';
        }
        else out[0]=(char)('0'+d.coefficient);
        char *suffix=out+digits+(digits>1);
        suffix[0]='e'; suffix[1]=exp<0 ? '-' : '+';
        suffix[2]='0';
        write_digits(out+width,mag);
    }
    else if (point<=0) {
        out[0]='0'; out[1]='.';
        memset(out+2,'0',-point);
        write_digits(out+width,d.coefficient);
    }
    else if (point>=digits) {
        write_digits(out+digits,d.coefficient);
        memset(out+digits,'0',point-digits);
        memcpy(out+point,".0",2);
    }
    else {
        write_digits(out+width,d.coefficient);
        memmove(out,out+1,point);
        out[point]='.';
    }
    return width;
}

int json_decimal(double x,char *out)
{
    uint64_t bits;
    memcpy(&bits,&x,sizeof(bits));
    int sign=bits>>63, biased=(bits>>52)&2047;
    uint64_t hidden=UINT64_C(1)<<52;
    uint64_t m=bits&(hidden-1);
    if (biased==2047) {
        const char *word=m ? "NaN" : sign ? "-Infinity" : "Infinity";
        int len=m ? 3 : 8+sign;
        if (out) memcpy(out,word,len);
        return len;
    }
    if (sign && out) *out++='-';
    if (!biased && !m) {
        if (out) memcpy(out,"0.0",3);
        return sign+3;
    }
    if (biased) m|=hidden;
    int e=biased ? biased-1075 : -1074;
    // Integers through 2^53-1 have an exact fixed-point spelling.
    // For short dyadic fractions a terminating decimal with <=15
    // significant digits must also be shortest after removing zeros.
#ifndef NO_DYADIC
    if (e>=-60 && e<=0) {
        int shift=-e;
        uint64_t whole=m>>shift;
        if ((whole<<shift)==m)
            return sign+layout((Decimal){whole,0},out);
        if (shift>=8 && whole<10000000) {
            uint64_t units=m>>(shift-8);
            if ((units<<(shift-8))==m) {
                // units/256 == units*390625 / 10^8.
                uint64_t coefficient=units*390625;
                int exp=-8;
                while (coefficient%10==0) {
                    coefficient/=10;
                    exp++;
                }
                return sign+layout((Decimal){coefficient,exp},out);
            }
        }
    }
#endif
    return sign+layout(shortest(m,e,biased>1 && m==hidden,!out),out);
}
