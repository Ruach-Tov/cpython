/* Alternative tape for batches with at most 2^22 fields.
   One 32-bit word gives 22 field bits, 2 block bits, the hex flag,
   6 lane bits and a multiple-escape flag. A multi-hit block adds
   two words carrying its full mask. */
typedef struct {
    Py_ssize_t used, capacity;
    uint32_t words[];
} CompactTape;

static int
pack_hits(CompactTape **tape, const Dirty64 *hits, unsigned count)
{
    if (!count) return 1;
    CompactTape *p = *tape;
    Py_ssize_t used = p ? p->used : 0;
    if (!p || 3*count > p->capacity-used) {
        Py_ssize_t cap = p ? p->capacity : 16;
        while (cap < used+3*count) cap *= 2;
        if (cap > 262144) return 0;
        p = PyMem_Realloc(p,sizeof(*p)+cap*sizeof(uint32_t));
        if (!p) return 0;
        p->capacity = cap;
        *tape = p;
    }
    for (unsigned i=0; i<count; i++) {
        uint32_t key = hits[i].key;
        uint64_t bits = hits[i].mask;
        if (bits & (bits-1)) {
            p->words[used++] = (key<<7) | 64;
            memcpy(p->words+used,&bits,8);
            used += 2;
        }
        else p->words[used++] = (key<<7) | __builtin_ctzll(bits);
    }
    p->used = used;
    return 1;
}
