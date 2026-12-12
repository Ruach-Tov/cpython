// Linux GIL-only experiment. The owner outlives every exported buffer,
// including across a GIL release or a partial write in os.writev().
typedef struct {
    PyObject_HEAD
    PyObject *owner;
    const uint8_t *data;
    Py_ssize_t length;
} Borrow;

static int borrow_get(PyObject *op, Py_buffer *b, int flags)
{
    Borrow *v=(Borrow *)op;
    return PyBuffer_FillInfo(b,op,(void *)v->data,v->length,1,flags);
}
static void borrow_free(PyObject *op)
{
    Py_DECREF(((Borrow *)op)->owner);
    PyObject_Free(op);
}
static Py_ssize_t borrow_length(PyObject *op) { return ((Borrow *)op)->length; }
static PySequenceMethods borrow_sequence={.sq_length=borrow_length};
static PyBufferProcs borrow_protocol={.bf_getbuffer=borrow_get};
static PyTypeObject BorrowType={
    PyVarObject_HEAD_INIT(NULL,0)
    .tp_name="_json._Borrow",
    .tp_basicsize=sizeof(Borrow),
    .tp_flags=Py_TPFLAGS_DEFAULT,
    .tp_dealloc=borrow_free,
    .tp_as_sequence=&borrow_sequence,
    .tp_as_buffer=&borrow_protocol
};

// Coalesce punctuation, short fields and escapes. Bound both scratch and
// vector count. Decline before any I/O if the flat plan would overflow.
enum { MIN_RUN=1024, PARTS=64, SCRATCH=4096 };
typedef struct {
    uint8_t bytes[SCRATCH];
    Py_ssize_t used,begin;
    int count;
    PyObject *part[PARTS];
} Gather;

static int flush_part(Gather *g)
{
    if (g->used==g->begin) return 1;
    if (g->count==PARTS) return 0;
    PyObject *s=PyBytes_FromStringAndSize((char *)g->bytes+g->begin,g->used-g->begin);
    if (!s) return 0;
    g->part[g->count++]=s;
    g->begin=g->used;
    return 1;
}

static int run_part(Gather *g,PyObject *s,const uint8_t *p,Py_ssize_t n)
{
    if (n<MIN_RUN) {
        if (n>SCRATCH-g->used) return 0;
        memcpy(g->bytes+g->used,p,n);
        g->used+=n;
        return 1;
    }
    if (!flush_part(g) || g->count==PARTS) return 0;
    Borrow *v=PyObject_New(Borrow,&BorrowType);
    if (!v) return 0;
    v->owner=Py_NewRef(s);
    v->data=p;
    v->length=n;
    g->part[g->count++]=(PyObject *)v;
    return 1;
}

static VEC int gather_string(Gather *g,PyObject *s)
{
    if (!PyUnicode_CheckExact(s) || g->used==SCRATCH) return 0;
    Py_ssize_t n=PyUnicode_GET_LENGTH(s),start=0;
    g->bytes[g->used++]='"';
    if (PyUnicode_IS_ASCII(s) && n>=MIN_RUN) {
        const uint8_t *p=PyUnicode_1BYTE_DATA(s);
        for (Py_ssize_t i=0;i<n;) {
            int take=(int)Py_MIN(n-i,64);
            __m512i v=take==64 ? _mm512_loadu_si512(p+i) :
                _mm512_mask_loadu_epi8(_mm512_set1_epi8(65),(1ULL<<take)-1,p+i);
            uint64_t named,hex;
            classify(v,0,&named,&hex);
            for (uint64_t mask=named|hex;mask;mask&=mask-1) {
                Py_ssize_t j=i+__builtin_ctzll(mask);
                if (!run_part(g,s,p+start,j-start) || SCRATCH-g->used<6) return 0;
                g->used=ascii_escape_unichar(p[j],g->bytes,g->used);
                start=j+1;
            }
            i+=take;
        }
        if (!run_part(g,s,p+start,n-start)) return 0;
    }
    else {
        if (n>SCRATCH-g->used) return 0;
        int kind=PyUnicode_KIND(s);
        void *data=PyUnicode_DATA(s);
        Py_ssize_t size=u8walk(data,kind,n,NULL);
        if (size<0 || size>SCRATCH-g->used) return 0;
        g->used+=u8walk(data,kind,n,g->bytes+g->used);
    }
    if (g->used==SCRATCH) return 0;
    g->bytes[g->used++]='"';
    return 1;
}

static PyObject *try_gather(PyObject *self,PyObject *v)
{
    if (!PyDict_CheckExact(v)) Py_RETURN_NONE;
    if (PyType_Ready(&BorrowType)<0) return NULL;
    Gather g;
    g.used=g.begin=g.count=0;
    PyObject *key,*val,*result=NULL;
    Py_ssize_t pos=0;
    g.bytes[g.used++]='{';
    int first=1;
    while (PyDict_Next(v,&pos,&key,&val)) {
        if (!first) {
            if (SCRATCH-g.used<2) goto done;
            g.bytes[g.used++]=','; g.bytes[g.used++]=' ';
        }
        first=0;
        if (!gather_string(&g,key) || SCRATCH-g.used<2) goto done;
        g.bytes[g.used++]=':'; g.bytes[g.used++]=' ';
        // Skip sizing and encoding the last field if no span can be borrowed.
        if (!g.count && PyDict_GET_SIZE(v)==1 &&
            PyUnicode_CheckExact(val) && (!PyUnicode_IS_ASCII(val) ||
                                         PyUnicode_GET_LENGTH(val)<MIN_RUN)) goto done;
        if (!gather_string(&g,val)) goto done;
    }
    if (!g.count || g.used==SCRATCH) goto done;
    g.bytes[g.used++]='}';
    if (!flush_part(&g)) goto done;
    // The traversal has finished and all source spans are pinned.
    result=PyList_New(g.count);
    if (result) {
        for (int i=0;i<g.count;i++) PyList_SET_ITEM(result,i,g.part[i]);
        return result;
    }
done:
    for (int i=0;i<g.count;i++) Py_DECREF(g.part[i]);
    if (PyErr_Occurred()) return NULL;
    Py_RETURN_NONE;
}
