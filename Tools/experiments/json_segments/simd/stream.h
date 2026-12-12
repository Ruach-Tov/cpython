// Build the directory while sizing. Reserve room for at most 1/4
// occupied blocks, capped by the remaining per-call arena.
static VEC Py_ssize_t
stream_size(JSONWriter *w, const uint8_t *p, Py_ssize_t n, int ascii)
{
    size_t blocks=(n+63)/64, regions=(blocks+63)/64;
    size_t roots=LEVEL==3 && regions>1 ? (regions+63)/64 : 0;
    size_t room=16384-w->usedm;
    size_t words=Py_MIN(room,1+roots+regions+blocks/4);
    uint64_t *plan=NULL;
    w->pending=0;
    if (n>=1024 && (w->seen_escape || w->parts) && words>1+roots+regions) {
        size_t need=w->usedm+words;
        if(w->cap<need) {
            size_t cap=Py_MIN(16384,Py_MAX(64,Py_MAX(w->cap*2,need)));
            uint64_t *tmp=PyMem_Realloc(w->arena,cap*sizeof(*tmp));
            if(tmp) { w->arena=tmp; w->cap=cap; }
        }
        if(w->cap>=need) plan=w->arena+w->usedm;
    }
    Py_ssize_t total=n+2;
    size_t nr=0, used=0, capacity=0;
    uint64_t *mid=NULL,*out=NULL;
    if(plan) {
        mid=plan+1+roots;
        out=mid+regions;
        capacity=words-1-roots-regions;
        for(size_t k=0;k<roots;k++) plan[1+k]=0;
    }
    for(size_t r=0;r<regions;r++) {
        size_t end=Py_MIN((size_t)n,(r+1)*4096);
        uint64_t bits=0;
        for(size_t i=r*4096;i<end;i+=64) {
            __m512i x=end-i>=64 ? _mm512_loadu_si512(p+i) :
                _mm512_mask_loadu_epi8(_mm512_set1_epi8(65),(1ULL<<(end-i))-1,p+i);
            uint64_t s,h;
            classify(x,ascii,&s,&h);
            total+=_mm_popcnt_u64(s)+5*_mm_popcnt_u64(h);
            if(plan && (s|h)) {
                if(used==capacity) { plan=NULL; continue; }
                bits|=1ULL<<((i>>6)&63);
                out[used++]=s|h;
            }
        }
        if(plan) {
            if(roots) {
                if(!bits) continue;
                plan[1+r/64]|=1ULL<<(r&63);
            }
            mid[nr++]=bits;
        }
    }
    if(plan && used) {
        if(nr<regions) memmove(mid+nr,out,used*8);
        *plan=roots ? 3 : 2;
        w->pending=1+roots+nr+used;
    }
    return total;
}
