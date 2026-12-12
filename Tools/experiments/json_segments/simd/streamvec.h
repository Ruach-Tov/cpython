// CPython 3.12 GIL build, Linux, blocking stream, exclusive writer.
#include <sys/uio.h>
#include <errno.h>
enum { MAX_FIELDS=128, MAX_IOV=64, BORROW_MIN=1024 };
typedef struct {
    int fd, count;
    Py_ssize_t used, start, capacity;
    uint8_t *buf;
    struct iovec vec[MAX_IOV];
} Stream;

static void seal(Stream *w)
{
    if (w->used>w->start) {
        assert(w->count<MAX_IOV);
        w->vec[w->count++]=(struct iovec){w->buf+w->start,w->used-w->start};
        w->start=w->used;
    }
}

// All string owners are pinned across every GIL release. Reuse scratch
// only after the kernel has consumed the entire vector.
static int drain(Stream *w)
{
    seal(w);
    int i=0;
    while (i<w->count) {
        ssize_t n;
        int err;
        Py_BEGIN_ALLOW_THREADS
        n=writev(w->fd,w->vec+i,w->count-i);
        err=errno;
        Py_END_ALLOW_THREADS
        if (n<0 && err==EINTR) {
            if (PyErr_CheckSignals()<0) return 0;
            continue;
        }
        if (n<=0) {
            errno=n==0 ? EIO : err;
            PyErr_SetFromErrno(PyExc_OSError);
            return 0;
        }
        while (i<w->count && (size_t)n>=w->vec[i].iov_len) {
            n-=w->vec[i++].iov_len;
        }
        if (n) {
            w->vec[i].iov_base=(uint8_t *)w->vec[i].iov_base+n;
            w->vec[i].iov_len-=n;
        }
    }
    w->count=w->start=w->used=0;
    return 1;
}

static inline int room(Stream *w,Py_ssize_t n)
{
    return w->capacity-w->used>=n || drain(w);
}

static int ordinary(Stream *w,const uint8_t *p,Py_ssize_t n)
{
    if (!n) return 1;
    if (n<BORROW_MIN) {
        if (!room(w,n)) return 0;
        memcpy(w->buf+w->used,p,n);
        w->used+=n;
        return 1;
    }
    // Reserve space for pending transformed bytes and a later suffix.
    if (w->count>MAX_IOV-3 && !drain(w)) return 0;
    seal(w);
    w->vec[w->count++]=(struct iovec){(void *)p,n};
    return 1;
}

// Reject surrogates before the first syscall, even in the last field.
static VEC int valid_leaf(PyObject *s)
{
    if (!PyUnicode_CheckExact(s)) return 0;
    int k=PyUnicode_KIND(s);
    if (k==1) return 1;
    const void *p=PyUnicode_DATA(s);
    Py_ssize_t i=0,n=PyUnicode_GET_LENGTH(s);
    for (;n-i>=16;i+=16) {
        __m512i a=k==4 ? _mm512_loadu_si512((const uint32_t *)p+i) :
            _mm512_cvtepu16_epi32(_mm256_loadu_si256((const __m256i *)((const uint16_t *)p+i)));
        if (_mm512_cmplt_epu32_mask(_mm512_sub_epi32(a,_mm512_set1_epi32(0xd800)),
                                    _mm512_set1_epi32(2048))) return 0;
    }
    for (;i<n;i++) {
        Py_UCS4 c=PyUnicode_READ(k,p,i);
        if (Py_UNICODE_IS_SURROGATE(c)) return 0;
    }
    return 1;
}

static VEC int stream_leaf(Stream *w,PyObject *s)
{
    Py_ssize_t n=PyUnicode_GET_LENGTH(s);
    if (!room(w,1)) return 0;
    w->buf[w->used++]='"';
    if (PyUnicode_IS_ASCII(s) && n>=BORROW_MIN) {
        const uint8_t *p=PyUnicode_1BYTE_DATA(s);
        Py_ssize_t start=0;
        for (Py_ssize_t i=0;i<n;) {
            int take=(int)Py_MIN(n-i,64);
            __m512i v=take==64 ? _mm512_loadu_si512(p+i) :
                _mm512_mask_loadu_epi8(_mm512_set1_epi8(65),(1ULL<<take)-1,p+i);
            uint64_t named,hex;
            classify(v,0,&named,&hex);
            for (uint64_t mask=named|hex;mask;mask&=mask-1) {
                Py_ssize_t j=i+__builtin_ctzll(mask);
                if (!ordinary(w,p+start,j-start) || !room(w,6)) return 0;
                w->used=ascii_escape_unichar(p[j],w->buf,w->used);
                start=j+1;
            }
            i+=take;
        }
        if (!ordinary(w,p+start,n-start)) return 0;
    }
    else {
        int kind=PyUnicode_KIND(s);
        const uint8_t *p=PyUnicode_DATA(s);
        while (n) {
            // Six bytes per code point covers even escaped NUL.
            if (!room(w,96)) return 0;
            Py_ssize_t take=Py_MIN(n,(w->capacity-w->used)/6);
            if (take<n) take-=take%16;
            w->used+=u8walk(p,kind,take,w->buf+w->used);
            p+=kind*take;
            n-=take;
        }
    }
    if (!room(w,1)) return 0;
    w->buf[w->used++]='"';
    return 1;
}

static PyObject *try_stream(PyObject *self,PyObject *args)
{
    PyObject *x,*keys[MAX_FIELDS],*vals[MAX_FIELDS];
    Stream w;
    w.count=w.start=w.used=0;
    w.capacity=65536;
    if (!PyArg_ParseTuple(args,"iO|n",&w.fd,&x,&w.capacity)) return NULL;
    if (w.capacity<1024 || w.capacity>1048576) {
        PyErr_SetString(PyExc_ValueError,"scratch must be 1024..1048576 bytes");
        return NULL;
    }
    if (!PyDict_CheckExact(x) || PyDict_GET_SIZE(x)>MAX_FIELDS) Py_RETURN_FALSE;
    Py_ssize_t pos=0;
    int count=0;
    PyObject *key,*val;
    while (PyDict_Next(x,&pos,&key,&val)) {
        if (!valid_leaf(key) || !valid_leaf(val)) Py_RETURN_FALSE;
        keys[count]=key;
        vals[count++]=val;
    }
    for (int i=0;i<count;i++) {
        Py_INCREF(keys[i]);
        Py_INCREF(vals[i]);
    }
    int ok=0;
    w.buf=PyMem_Malloc(w.capacity);
    if (!w.buf) {
        PyErr_NoMemory();
        goto done;
    }
    w.buf[w.used++]='{';
    for (int i=0;i<count;i++) {
        if (i) {
            if (!room(&w,2)) goto done;
            w.buf[w.used++]=','; w.buf[w.used++]=' ';
        }
        if (!stream_leaf(&w,keys[i]) || !room(&w,2)) goto done;
        w.buf[w.used++]=':'; w.buf[w.used++]=' ';
        if (!stream_leaf(&w,vals[i])) goto done;
    }
    if (!room(&w,1)) goto done;
    w.buf[w.used++]='}';
    ok=drain(&w);
done:
    PyMem_Free(w.buf);
    for (int i=0;i<count;i++) {
        Py_DECREF(keys[i]);
        Py_DECREF(vals[i]);
    }
    if (!ok) return NULL;
    Py_RETURN_TRUE;
}
