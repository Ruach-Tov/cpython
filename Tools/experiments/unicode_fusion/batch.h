/* One JSON layer over a snapshot of short ASCII slices. No Python object
   layout crosses the boundary to the optional LLVM classifier. */
typedef struct {
    const uint8_t *src;
    uint64_t len;
} Span64;

typedef struct {
    uint64_t key;  /* field index, two block bits, one hex-present bit */
    uint64_t mask;
} Dirty64;

typedef struct {
    Py_ssize_t used, capacity;
    Dirty64 hits[];
} MaskTape;

#define BATCH_FIELDS 64
#define FIELD_LIMIT 256

/* Flatten each tile into 64-byte spans. A field may use up to four.
   Keep the ordinary path free of allocation and callbacks. */
#ifdef BATCH_IR
extern __attribute__((visibility("hidden"))) uint64_t
batch_masks(const Span64 *, uint64_t, Dirty64 *, uint64_t *);
#else
static VEC __attribute__((noinline)) uint64_t
batch_masks(const Span64 *spans, uint64_t n, Dirty64 *hits, uint64_t *extra)
{
    uint64_t used = 0, growth = 0;
    for (uint64_t i=0; i<n; i++) {
        uint64_t len = spans[i].len;
        const uint8_t *p = spans[i].src;
        __m512i x = len == 64 ? _mm512_loadu_si512(p) :
            _mm512_mask_loadu_epi8(_mm512_set1_epi8(65),_bzhi_u64(~0ULL,len),p);
        __mmask64 low = _mm512_cmplt_epu8_mask(x,_mm512_set1_epi8(32));
        __mmask64 punct = _kor_mask64(_mm512_cmpeq_epi8_mask(x,_mm512_set1_epi8(34)),
                                      _mm512_cmpeq_epi8_mask(x,_mm512_set1_epi8(92)));
        uint64_t mask = _kor_mask64(low,punct);
        if (!mask) continue;
        __mmask64 named = _mm512_cmplt_epu8_mask(
            _mm512_sub_epi8(x,_mm512_set1_epi8(8)),_mm512_set1_epi8(6));
        named &= ~_mm512_cmpeq_epi8_mask(x,_mm512_set1_epi8(11));
        uint64_t hex = low & ~named;
        growth += _mm_popcnt_u64(mask) + 4*_mm_popcnt_u64(hex);
        hits[used++] = (Dirty64){2*i + (hex != 0), mask};
    }
    *extra = growth;
    return used;
}
#endif

/* Allocation failure or ineligible fields discard only this trial. */
static int
append_masks(MaskTape **tape, const Dirty64 *hits, Py_ssize_t count)
{
    if (!count) return 1;
    MaskTape *p = *tape;
    Py_ssize_t used = p ? p->used : 0;
    if (!p || count > p->capacity-used) {
        Py_ssize_t cap = p ? 2*p->capacity : 16;
        while (cap < used+count) cap *= 2;
        /* Bound the optional cache per instruction. */
        if (cap > 65536) return 0;
        p = PyMem_Realloc(p,sizeof(*p)+cap*sizeof(Dirty64));
        if (!p) return 0;
        p->capacity = cap;
        *tape = p;
    }
    memcpy(p->hits+used,hits,count*sizeof(*hits));
    p->used = used+count;
    return 1;
}

static VEC inline Py_ssize_t
emit_mask(uint8_t *out, const uint8_t *s, unsigned n, Dirty64 hit)
{
#ifdef BATCH_REMASK
    /* Same block index and tape footprint, regenerate lane positions. */
    __m512i v = _mm512_mask_loadu_epi8(_mm512_set1_epi8(65),_bzhi_u64(~0ULL,n),s);
    uint64_t bits = filter_mask(v,2);
#else
    uint64_t bits = hit.mask;
#endif
    if (!(hit.key & 1) && (bits & (bits-1))) {
        __m512i x = n == 64 ? _mm512_loadu_si512(s) :
            _mm512_maskz_loadu_epi8(_bzhi_u64(~0ULL,n),s);
        unsigned at = send32(out,_mm512_castsi512_si256(x),bits,Py_MIN(n,32));
        if (n > 32) at += send32(out+at,_mm512_extracti64x4_epi64(x,1),bits>>32,n-32);
        return at;
    }
    unsigned start = 0, at = 0;
    while (bits) {
        unsigned i = __builtin_ctzll(bits);
        if (i > start) {
            memcpy(out+at,s+start,i-start);
            at += i-start;
        }
        uint16_t code = u8actions[s[i]];
        if (code == 1) {
            memcpy(out+at,"\\u00",4);
            out[at+4] = "0123456789abcdef"[s[i]>>4];
            out[at+5] = "0123456789abcdef"[s[i]&15];
            at += 6;
        }
        else {
            memcpy(out+at,&code,2);
            at += 2;
        }
        start = i+1;
        bits &= bits-1;
    }
    if (n > start) memcpy(out+at,s+start,n-start);
    return at+n-start;
}

/* Replay a range of proven exact ASCII slices. Only keys present in
   the ordered tape interrupt a direct copy. */
static VEC int
emit_fields(Transform *t, PyObject *src, Py_ssize_t first, Py_ssize_t end,
            const Dirty64 *hits, Py_ssize_t count)
{
    uint8_t *out = t->out.data;
    Py_ssize_t at = t->out.at;
    for (Py_ssize_t i=first; i<end; i++) {
        PyObject *s = PyTuple_GET_ITEM(src,i);
        Py_ssize_t n = PyUnicode_GET_LENGTH(s)-2;
        if (n <= 0) continue;
        const uint8_t *p = PyUnicode_1BYTE_DATA(s)+1;
        unsigned start = 0;
        while (count && (hits->key>>3) == (uint64_t)i) {
            unsigned j = ((hits->key>>1)&3)*64;
            if (j > start) {
                memcpy(out+at,p+start,j-start);
                at += j-start;
            }
            unsigned len = Py_MIN(n-j,64);
            at += emit_mask(out+at,p+j,len,*hits++);
            start = j+len;
            count--;
        }
        if (n > start) {
            memcpy(out+at,p+start,n-start);
            at += n-start;
        }
    }
    t->out.at = at;
    return count == 0 && at <= t->size.size;
}

/* A private trial never mutates the instruction until all fields pass.
   The tuple owns exact immutable strings until both walks finish. */
static int
scan_fields(Transform *t, Instruction *ins)
{
    PyObject *src = ins->source;
    Py_ssize_t n = PyTuple_GET_SIZE(src);
    if (n < 16 || (uint64_t)n > UINT64_MAX/8) return 0;
    /* Preserve the existing identity shortcut for a repeated prefix. */
    if (PyTuple_GET_ITEM(src,0) == PyTuple_GET_ITEM(src,1) &&
        PyTuple_GET_ITEM(src,1) == PyTuple_GET_ITEM(src,2)) return 0;
    MaskTape *tape = NULL;
    Py_ssize_t length = 0;
    Span64 spans[4*BATCH_FIELDS];
    Dirty64 hits[4*BATCH_FIELDS];
    uint64_t keys[4*BATCH_FIELDS];
    for (Py_ssize_t first=0; first<n;) {
        Py_ssize_t end = first+Py_MIN(n-first,BATCH_FIELDS);
        unsigned blocks = 0;
        Py_ssize_t bytes = 0;
        for (Py_ssize_t i=first; i<end; i++) {
            PyObject *s = PyTuple_GET_ITEM(src,i);
            if (!PyUnicode_CheckExact(s) || !PyUnicode_IS_ASCII(s)) goto skip;
            Py_ssize_t len = PyUnicode_GET_LENGTH(s)-2;
            if (len > FIELD_LIMIT) goto skip;
            if (len <= 0) continue;
            bytes += len;
            const uint8_t *p = PyUnicode_1BYTE_DATA(s)+1;
            for (unsigned j=0; j<len; j+=64) {
                keys[blocks] = ((uint64_t)i<<3) + (j>>5);
                spans[blocks++] = (Span64){p+j,Py_MIN(64,len-j)};
            }
        }
        uint64_t extra;
        unsigned used = batch_masks(spans,blocks,hits,&extra);
        bytes += extra;
        if (bytes > PY_SSIZE_T_MAX-length) goto skip;
        length += bytes;
        for (unsigned k=0; k<used; k++) {
            hits[k].key = keys[hits[k].key>>1] | (hits[k].key&1);
        }
#ifdef BATCH_RESCAN
        if (t->out.data && !emit_fields(t,src,first,end,hits,used)) goto skip;
#else
        if (!append_masks(&tape,hits,used)) goto skip;
#endif
        first = end;
    }
    if (!t->out.data) {
        if (length > PY_SSIZE_T_MAX-t->size.size) goto skip;
        t->size.size += length;
        ins->length = length;
        ins->state.batch = tape;
        ins->op = MASKED_SLICES;
    }
    return 1;
skip:
    PyMem_Free(tape);
    return 0;
}

static int
replay_fields(Transform *t, Instruction *ins)
{
    PyObject *src = ins->source;
    Py_ssize_t n = PyTuple_GET_SIZE(src);
    if (ins->length > t->size.size-t->out.at) return 0;
    Py_ssize_t end = t->out.at+ins->length;
    if (t->out.kind != 1) {
        for (Py_ssize_t i=0; i<n; i++) {
            if (!filtered_string(t,2,PyTuple_GET_ITEM(src,i),1)) return 0;
        }
    }
    else {
#ifdef BATCH_RESCAN
        if (!scan_fields(t,ins)) return 0;
#else
        MaskTape *p = ins->state.batch;
        if (!emit_fields(t,src,0,n,p ? p->hits : NULL,p ? p->used : 0)) return 0;
#endif
    }
    return t->out.at == end;
}
