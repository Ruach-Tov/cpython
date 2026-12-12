// Saved words: kind (0 = flat, 2 = block map, 3 = region + block maps),
// optional region map, block maps, then exception bits for nonempty blocks.
// Arena capacity is per serialization, not per string.
static VEC Py_ssize_t
vsize(JSONWriter *w, const uint8_t *p, Py_ssize_t n, int ascii)
{
    size_t blocks=(n+63)/64, regions=(blocks+63)/64;
    size_t roots=LEVEL==3 && regions>1 ? (regions+63)/64 : 0;
    size_t words=1+roots+regions+blocks;
    uint64_t *plan=NULL;
    w->pending=0;
    if (n>=1024 && (w->seen_escape || w->parts) && w->usedm+words<=16384) {
        size_t need=w->usedm+words;
        if (w->cap<need) {
            size_t cap=Py_MIN(16384,Py_MAX(64,Py_MAX(w->cap*2,need)));
            uint64_t *tmp=PyMem_Realloc(w->arena,cap*sizeof(*tmp));
            if (tmp) { w->arena=tmp; w->cap=cap; }
        }
        if (w->cap>=need) plan=w->arena+w->usedm;
    }
    uint64_t *masks=plan ? plan+1+roots+regions : NULL;
    Py_ssize_t total=n+2;
    uint64_t hex=0;
    size_t events=0;
    for (Py_ssize_t i=0;i<n;i+=64) {
        __m512i x=n-i>=64 ? _mm512_loadu_si512(p+i) :
            _mm512_mask_loadu_epi8(_mm512_set1_epi8(65),(1ULL<<(n-i))-1,p+i);
        uint64_t s,h;
        classify(x,ascii,&s,&h);
        if (masks) { masks[i/64]=s|h; hex|=h; }
        size_t count=_mm_popcnt_u64(s)+_mm_popcnt_u64(h);
        total+=count+4*_mm_popcnt_u64(h);
        events+=count;
    }
    if (!plan || !events) return total;
    *plan=0;
    if (!hex) w->pending=words;
    if (events>(size_t)n/4) return total;
    uint64_t *top=plan+1, *mid=top+roots;
    for (size_t i=0;i<roots;i++) top[i]=0;
    size_t active=0, nr=0;
    for (size_t r=0;r<regions;r++) {
        uint64_t bits=0;
        size_t start=64*r, end=Py_MIN(blocks,start+64);
        for (size_t j=start;j<end;j+=8) {
            __m512i m=_mm512_maskz_loadu_epi64((1u<<Py_MIN(8,end-j))-1,masks+j);
            bits|=(uint64_t)_mm512_test_epi64_mask(m,m)<<(j-start);
        }
        active+=_mm_popcnt_u64(bits);
        if (roots) {
            if (!bits) continue;
            top[r/64]|=1ULL<<(r%64);
        }
        mid[nr++]=bits;
    }
    if (active*4>blocks) return total;
    // Compact toward lower addresses, leaving unread masks intact.
    uint64_t *out=mid+nr;
    size_t written=0;
    for (size_t j=0;j<nr;j++) {
        uint64_t bits=mid[j];
        size_t r=j;
        if (roots) {
            // Resolve region in order via a scan cursor.
            break;
        }
        while(bits) {
            out[written++]=masks[64*r+__builtin_ctzll(bits)];
            bits&=bits-1;
        }
    }
    if (roots) {
        size_t j=0;
        for (size_t k=0;k<roots;k++) {
            uint64_t region=top[k];
            while (region) {
                size_t r=64*k+__builtin_ctzll(region);
                uint64_t bits=mid[j++];
                while(bits) {
                    out[written++]=masks[64*r+__builtin_ctzll(bits)];
                    bits&=bits-1;
                }
                region&=region-1;
            }
        }
    }
    *plan=roots ? 3 : 2;
    w->pending=1+roots+nr+written;
    return total;
}
