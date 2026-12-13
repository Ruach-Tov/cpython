/* Uniform 16- or 32-byte slices inside one JSON string. The owned
   snapshot keeps all exact compact ASCII strings alive across replay. */
static inline const uint8_t *
lane_source(PyObject *s)
{
    return (const uint8_t *)((PyASCIIObject *)s+1)+1;
}

static inline int
lane_ok(PyObject *s, unsigned width)
{
    return PyUnicode_CheckExact(s) && PyUnicode_IS_COMPACT_ASCII(s) &&
           PyUnicode_GET_LENGTH(s) == width+2;
}

/* Load exactly the payload of each field. No adjacent storage is assumed.
   An incomplete final group uses ordinary padding during classification. */
static VEC inline __m512i
lane_load(PyObject **items, unsigned width, unsigned count)
{
    if (width == 16 && count == 4) {
        __m512i x = _mm512_castsi128_si512(_mm_loadu_si128((const __m128i *)lane_source(items[0])));
        x = _mm512_inserti32x4(x,_mm_loadu_si128((const __m128i *)lane_source(items[1])),1);
        x = _mm512_inserti32x4(x,_mm_loadu_si128((const __m128i *)lane_source(items[2])),2);
        return _mm512_inserti32x4(x,_mm_loadu_si128((const __m128i *)lane_source(items[3])),3);
    }
    if (width == 32 && count == 2) {
        __m512i x = _mm512_castsi256_si512(_mm256_loadu_si256((const __m256i *)lane_source(items[0])));
        return _mm512_inserti64x4(x,_mm256_loadu_si256((const __m256i *)lane_source(items[1])),1);
    }
    uint8_t tail[64];
    memset(tail,'A',64);
    for (unsigned j=0; j<count; j++) memcpy(tail+j*width,lane_source(items[j]),width);
    return _mm512_loadu_si512(tail);
}

static VEC inline int
lane_tile(PyObject **items, Py_ssize_t first, Py_ssize_t end,
          Dirty64 *hits, Py_ssize_t *length, unsigned width)
{
    int used = 0;
    Py_ssize_t bytes = (end-first)*width;
    for (Py_ssize_t i=first; i<end;) {
        unsigned count = Py_MIN(end-i,64/width);
        for (unsigned j=0; j<count; j++)
            if (!lane_ok(items[i+j],width)) return -1;
        __m512i x = lane_load(items+i,width,count);
        uint64_t named, hex;
        classify(x,0,&named,&hex);
        uint64_t mask = named|hex;
        if (mask) {
            bytes += _mm_popcnt_u64(mask)+4*_mm_popcnt_u64(hex);
#ifdef SPLIT_LANES
            /* Isolate sizing by feeding the original per-field replay. */
            uint64_t part = (UINT64_C(1)<<width)-1;
            for (unsigned j=0; j<count; j++,mask>>=width,hex>>=width) {
                if (mask & part) {
                    uint64_t key = ((uint64_t)(i+j)<<3) | ((hex&part)!=0);
                    hits[used++] = (Dirty64){key,mask&part};
                }
            }
#else
            hits[used++] = (Dirty64){((uint64_t)i<<3) | (hex!=0),mask};
#endif
        }
        i += count;
    }
    if (bytes > PY_SSIZE_T_MAX-*length) return -1;
    *length += bytes;
    return used;
}

#ifdef COMPACT_LANES
typedef CompactTape LaneTape;
#define save_lanes pack_hits
#else
typedef MaskTape LaneTape;
#define save_lanes append_masks
#endif

static VEC int
plan_lanes(Transform *t, Instruction *ins, unsigned width)
{
    PyObject *src = ins->source;
    PyObject **items = PySequence_Fast_ITEMS(src);
    Py_ssize_t n = PyTuple_GET_SIZE(src);
    LaneTape *tape = NULL;
    Py_ssize_t length = 0;
#ifdef ADAPT_LANES
    /* Zero masks are absent from ordinary records. Use one as a marker
       before a heterogeneous tile's unchanged per-field records. */
    Dirty64 hits[1+4*BATCH_FIELDS];
#else
    Dirty64 hits[BATCH_FIELDS];
#endif
    for (Py_ssize_t first=0; first<n;) {
        Py_ssize_t end = first+Py_MIN(n-first,BATCH_FIELDS);
        int used = width==16 ? lane_tile(items,first,end,hits,&length,16)
                             : lane_tile(items,first,end,hits,&length,32);
#ifdef ADAPT_LANES
        if (used < 0) {
            /* lane_tile commits length only on success. */
            used = size_tile(src,first,end,hits+1,&length);
            if (used < 0) goto skip;
            hits[0] = (Dirty64){(uint64_t)first<<3,0};
            used++;
        }
#endif
        if (used < 0 || !save_lanes(&tape,hits,used)) goto skip;
        first = end;
    }
    if (length > PY_SSIZE_T_MAX-t->size.size) goto skip;
    t->size.size += length;
    ins->length = length;
    ins->state.batch = tape;
#ifdef SPLIT_LANES
    ins->op = MASKED_SLICES;
#else
    ins->op = GROUPED_SLICES;
#endif
    return 1;
skip:
    PyMem_Free(tape);
    return 0;
}

static VEC int
write_lanes(Transform *t, Instruction *ins, unsigned width)
{
    PyObject **items = PySequence_Fast_ITEMS(ins->source);
    Py_ssize_t n = PyTuple_GET_SIZE(ins->source);
    LaneTape *p = ins->state.batch;
    Py_ssize_t left = p ? p->used : 0;
    Py_ssize_t at = t->out.at;
    uint8_t *out = t->out.data;
#ifdef COMPACT_LANES
    const uint32_t *words = p ? p->words : NULL;
#else
    const Dirty64 *hits = p ? p->hits : NULL;
#endif
    for (Py_ssize_t i=0; i<n;) {
        unsigned count = Py_MIN(n-i,64/width);
        unsigned len = count*width;
#ifdef ADAPT_LANES
        /* Test before loading. A marked tile can contain shorter strings. */
        if (left && !hits->mask && (hits->key>>3)==(uint64_t)i) {
            Py_ssize_t end = i+Py_MIN(BATCH_FIELDS,n-i);
            hits++;
            left--;
            Py_ssize_t used = 0;
            while (used<left && (hits[used].key>>3)<(uint64_t)end) used++;
            t->out.at = at;
            if (!emit_fields(t,ins->source,i,end,hits,used)) return 0;
            at = t->out.at;
            hits += used;
            left -= used;
            i = end;
            continue;
        }
#endif
        __m512i x = lane_load(items+i,width,count);
#ifdef COMPACT_LANES
        int dirty = left && (*words>>10)==(uint64_t)i;
#else
        int dirty = left && (hits->key>>3)==(uint64_t)i;
#endif
        if (!dirty) {
            _mm512_mask_storeu_epi8(out+at,_bzhi_u64(~0ULL,len),x);
            at += len;
        }
        else {
#ifdef COMPACT_LANES
            uint32_t word = *words++;
            Dirty64 hit = {.key=word>>7};
            if (word&64) {
                memcpy(&hit.mask,words,8);
                words += 2;
                left -= 2;
            }
            else hit.mask = UINT64_C(1)<<(word&63);
#else
            Dirty64 hit = *hits++;
#endif
            left--;
            if (hit.key&1) {
                uint8_t tmp[64];
                _mm512_storeu_si512(tmp,x);
                at += emit_mask(out+at,tmp,len,hit);
            }
            else {
                at += send32(out+at,_mm512_castsi512_si256(x),hit.mask,Py_MIN(32,len));
                if (len>32)
                    at += send32(out+at,_mm512_extracti64x4_epi64(x,1),hit.mask>>32,len-32);
            }
        }
        i += count;
    }
    t->out.at = at;
    return left == 0;
}
