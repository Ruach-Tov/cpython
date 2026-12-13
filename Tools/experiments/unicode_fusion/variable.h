/* One JSON layer, exact compact ASCII. A tile of at most 64 fields
   becomes a byte stream. Its block keys occupy [first,end), since
   no field contributes more than 64 bytes. */
#define PACK_BYTES (64*BATCH_FIELDS)

static VEC inline void
copy_field(uint8_t *dst, const uint8_t *src, unsigned len)
{
#ifdef PACK_LIBC
    memcpy(dst,src,len);
#else
    __mmask64 lanes = _bzhi_u64(~0ULL,len);
    __m512i x = _mm512_maskz_loadu_epi8(lanes,src);
    _mm512_mask_storeu_epi8(dst,lanes,x);
#endif
}

static VEC inline int
gather_fields(uint8_t *dst, PyObject **items, Py_ssize_t first, Py_ssize_t end,
              int validate)
{
    unsigned used = 0;
    for (Py_ssize_t i=first; i<end; i++) {
        PyObject *s = items[i];
        if (validate && (!PyUnicode_CheckExact(s) || !PyUnicode_IS_COMPACT_ASCII(s)))
            return -1;
        Py_ssize_t n = PyUnicode_GET_LENGTH(s)-2;
        if (validate && n > 64) return -1;
        if (n <= 0) continue;
        copy_field(dst+used,lane_source(s),n);
        used += n;
    }
    return used;
}

/* An over-width tile can reuse v2 per-field records. Zero masks
   never occur among dirty blocks, so replay can distinguish this marker. */
static __attribute__((noinline)) int
exception_tile(PyObject *src, Py_ssize_t first, Py_ssize_t end,
               Py_ssize_t *length, MaskTape **tape)
{
    Dirty64 hits[1+4*BATCH_FIELDS];
    int used = size_tile(src,first,end,hits+1,length);
    if (used < 0) return 0;
    hits[0] = (Dirty64){(uint64_t)first<<3,0};
    return append_masks(tape,hits,used+1);
}

static VEC int
plan_variable(Transform *t, Instruction *ins)
{
    PyObject **items = PySequence_Fast_ITEMS(ins->source);
    Py_ssize_t n = PyTuple_GET_SIZE(ins->source), length = 0;
    MaskTape *tape = NULL;
    _Alignas(64) uint8_t tile[PACK_BYTES];
    Dirty64 hits[BATCH_FIELDS];
    for (Py_ssize_t first=0; first<n;) {
        Py_ssize_t end = first+Py_MIN(n-first,BATCH_FIELDS);
        int bytes = gather_fields(tile,items,first,end,1);
        if (bytes < 0) {
            if (!exception_tile(ins->source,first,end,&length,&tape)) goto skip;
            first = end;
            continue;
        }
        int used = 0, growth = 0;
        for (int j=0; j<bytes; j+=64) {
            __m512i x = _mm512_mask_loadu_epi8(_mm512_set1_epi8(65),
                                               _bzhi_u64(~0ULL,Py_MIN(64,bytes-j)),tile+j);
            uint64_t named,hex;
            classify(x,0,&named,&hex);
            if (named|hex) {
                growth += _mm_popcnt_u64(named)+5*_mm_popcnt_u64(hex);
                uint64_t key = ((uint64_t)(first+j/64)<<3) | (hex!=0);
                hits[used++] = (Dirty64){key,named|hex};
            }
        }
        if (bytes+growth > PY_SSIZE_T_MAX-length) goto skip;
        length += bytes+growth;
        if (!append_masks(&tape,hits,used)) goto skip;
        first = end;
    }
    if (length > PY_SSIZE_T_MAX-t->size.size) goto skip;
    t->size.size += length;
    ins->length = length;
    ins->state.batch = tape;
    ins->op = VARIABLE_SLICES;
    return 1;
skip:
    PyMem_Free(tape);
    return 0;
}

/* Replay the same immutable slices. Only dirty tiles need scratch. */
static VEC int
write_variable(Transform *t, Instruction *ins)
{
    PyObject **items = PySequence_Fast_ITEMS(ins->source);
    Py_ssize_t n = PyTuple_GET_SIZE(ins->source);
    MaskTape *p = ins->state.batch;
    Py_ssize_t left = p ? p->used : 0;
    const Dirty64 *hits = p ? p->hits : NULL;
    uint8_t *out = t->out.data;
    Py_ssize_t at = t->out.at;
    _Alignas(64) uint8_t tile[PACK_BYTES];
    for (Py_ssize_t first=0; first<n;) {
        Py_ssize_t end = first+Py_MIN(n-first,BATCH_FIELDS);
        if (!left || (hits->key>>3)>=(uint64_t)end) {
            at += gather_fields(out+at,items,first,end,0);
        }
        else if (!hits->mask) {
            hits++;
            left--;
            Py_ssize_t count = 0;
            while (count < left && (hits[count].key>>3)<(uint64_t)end) count++;
            t->out.at = at;
            if (!emit_fields(t,ins->source,first,end,hits,count)) return 0;
            at = t->out.at;
            hits += count;
            left -= count;
        }
        else {
            int bytes = gather_fields(tile,items,first,end,0);
            int start = 0;
            while (left && (hits->key>>3)<(uint64_t)end) {
                int j = ((hits->key>>3)-first)*64;
                if (j > start) {
                    memcpy(out+at,tile+start,j-start);
                    at += j-start;
                }
                unsigned len = Py_MIN(64,bytes-j);
#ifdef PACK_VECTOR
                if (!(hits->key&1)) {
                    __m512i x = _mm512_maskz_loadu_epi8(_bzhi_u64(~0ULL,len),tile+j);
                    at += send32(out+at,_mm512_castsi512_si256(x),hits->mask,Py_MIN(32,len));
                    if (len>32)
                        at += send32(out+at,_mm512_extracti64x4_epi64(x,1),hits->mask>>32,len-32);
                }
                else at += emit_mask(out+at,tile+j,len,*hits);
                hits++;
#else
                at += emit_mask(out+at,tile+j,len,*hits++);
#endif
                left--;
                start = j+len;
            }
            if (bytes > start) {
                memcpy(out+at,tile+start,bytes-start);
                at += bytes-start;
            }
        }
        first = end;
    }
    t->out.at = at;
    return left==0;
}

/* Keep the v2 fixed path when the first eight widths agree. */
static int
try_variable(Transform *t, Instruction *ins)
{
    PyObject **items = PySequence_Fast_ITEMS(ins->source);
    if (!PyUnicode_CheckExact(items[0])) return 0;
    Py_ssize_t width = PyUnicode_GET_LENGTH(items[0])-2;
    if (width > 64) return 0;
    if (width == 16 || width == 32 || width == 64) {
        Py_ssize_t i=1;
        for (; i<8; i++)
            if (!lane_ok(items[i],width)) break;
        if (i==8) return 0;
    }
    return plan_variable(t,ins);
}
