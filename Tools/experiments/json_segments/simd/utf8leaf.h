// Strict UTF-8, ensure_ascii=False. A surrogate declines the entire plan,
// preserving CPython's error object and offsets in the reference fallback.
static inline int
u8width(Py_UCS4 c)
{
    if (c<32) return (c==8 || c==9 || c==10 || c==12 || c==13) ? 2 : 6;
    if (c<128) return 1+(c=='"' || c=='\\');
    if (Py_UNICODE_IS_SURROGATE(c)) return -1;
    return 2+(c>=2048)+(c>=65536);
}

static inline Py_ssize_t
u8one(uint8_t *dst, Py_ssize_t pos, Py_UCS4 c)
{
    if (c<32 || c=='"' || c=='\\') return ascii_escape_unichar(c,dst,pos);
    if (c<128) dst[pos++]=c;
    else {
        if (c<2048) dst[pos++]=0xc0|(c>>6);
        else {
            if (c<65536) dst[pos++]=0xe0|(c>>12);
            else {
                dst[pos++]=0xf0|(c>>18);
                dst[pos++]=0x80|((c>>12)&63);
            }
            dst[pos++]=0x80|((c>>6)&63);
        }
        dst[pos++]=0x80|(c&63);
    }
    return pos;
}

// Count or write 16 code points. Narrow ordinary blocks straight into
// the output, including four-byte PEP 393 strings with sparse emoji.
static VEC inline Py_ssize_t
u8walk(const void *data,int kind,Py_ssize_t n,uint8_t *out)
{
    Py_ssize_t pos=0,i=0;
    for (;n-i>=16;i+=16) {
        __m512i v;
        if (kind==4) v=_mm512_loadu_si512((const uint32_t *)data+i);
        else if (kind==2) v=_mm512_cvtepu16_epi32(_mm256_loadu_si256((const __m256i *)((const uint16_t *)data+i)));
        else v=_mm512_cvtepu8_epi32(_mm_loadu_si128((const __m128i *)((const uint8_t *)data+i)));
        unsigned esc=_mm512_cmplt_epu32_mask(v,_mm512_set1_epi32(32)) |
                     _mm512_cmpeq_epi32_mask(v,_mm512_set1_epi32(34)) |
                     _mm512_cmpeq_epi32_mask(v,_mm512_set1_epi32(92));
        unsigned high=_mm512_cmpge_epu32_mask(v,_mm512_set1_epi32(128));
        if (!(esc|high)) {
            if (out) _mm_storeu_si128((__m128i *)(out+pos),_mm512_cvtepi32_epi8(v));
            pos+=16;
        }
        else if (out && !esc) {
            // One UTF-8 spelling per 32-bit lane, least significant byte
            // first. NUL always takes the escape path so zero padding is
            // unambiguous. Masked stores cannot overrun the final byte.
            __mmask16 three=_mm512_cmpge_epu32_mask(v,_mm512_set1_epi32(2048));
            __mmask16 four=_mm512_cmpge_epu32_mask(v,_mm512_set1_epi32(65536));
            __m512i tail=_mm512_or_si512(_mm512_and_si512(v,_mm512_set1_epi32(63)),_mm512_set1_epi32(128));
            __m512i two=_mm512_or_si512(_mm512_srli_epi32(v,6),_mm512_set1_epi32(0xc0));
            two=_mm512_or_si512(two,_mm512_slli_epi32(tail,8));
            __m512i packed=_mm512_mask_mov_epi32(v,high,two);
            if (three) {
                __m512i second=_mm512_or_si512(_mm512_and_si512(_mm512_srli_epi32(v,6),_mm512_set1_epi32(63)),_mm512_set1_epi32(128));
                __m512i pair=_mm512_or_si512(second,_mm512_slli_epi32(tail,8));
                __m512i lead=_mm512_or_si512(_mm512_srli_epi32(v,12),_mm512_set1_epi32(0xe0));
                packed=_mm512_mask_mov_epi32(packed,three,_mm512_or_si512(lead,_mm512_slli_epi32(pair,8)));
                if (four) {
                    __m512i next=_mm512_or_si512(_mm512_and_si512(_mm512_srli_epi32(v,12),_mm512_set1_epi32(63)),_mm512_set1_epi32(128));
                    lead=_mm512_or_si512(_mm512_srli_epi32(v,18),_mm512_set1_epi32(0xf0));
                    lead=_mm512_or_si512(lead,_mm512_slli_epi32(next,8));
                    packed=_mm512_mask_mov_epi32(packed,four,_mm512_or_si512(lead,_mm512_slli_epi32(pair,16)));
                }
            }
            uint64_t keep=_mm512_cmpneq_epi8_mask(packed,_mm512_setzero_si512());
            int bytes=__builtin_popcountll(keep);
            _mm512_mask_storeu_epi8(out+pos,_bzhi_u64(~0ULL,bytes),_mm512_maskz_compress_epi8(keep,packed));
            pos+=bytes;
        }
        else if (!esc) {
            if (_mm512_cmplt_epu32_mask(_mm512_sub_epi32(v,_mm512_set1_epi32(0xd800)),
                                        _mm512_set1_epi32(2048))) return -1;
            pos+=16+__builtin_popcount(high)
                +__builtin_popcount(_mm512_cmpge_epu32_mask(v,_mm512_set1_epi32(2048)))
                +__builtin_popcount(_mm512_cmpge_epu32_mask(v,_mm512_set1_epi32(65536)));
        }
        else {
            for (int j=0;j<16;j++) {
                Py_UCS4 c=PyUnicode_READ(kind,data,i+j);
                if (out) pos=u8one(out,pos,c);
                else {
                    int w=u8width(c);
                    if (w<0) return -1;
                    pos+=w;
                }
            }
        }
    }
    for (;i<n;i++) {
        Py_UCS4 c=PyUnicode_READ(kind,data,i);
        if (out) pos=u8one(out,pos,c);
        else {
            int w=u8width(c);
            if (w<0) return -1;
            pos+=w;
        }
    }
    return pos;
}
