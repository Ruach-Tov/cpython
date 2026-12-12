// CPython 3.12 GIL-only experiment. Between the two walks the exact
// containers remain reachable from the argument. No user code, release
// of the GIL, or GC-tracked allocation is permitted in either walk.
#define NP_DEPTH 96
#define NP_LIMIT (1u << 20)
typedef struct {
    PyObject *source;
    Py_ssize_t length;
    uint16_t op;
} NPString;
typedef struct {
    JSONWriter w;
    PyEncoderObject *enc;
    PyObject *active[NP_DEPTH];
    NPString cache[32];
    uint16_t local[128], *ops;
    size_t count, capacity, index;
    char *numbers;
    size_t used, cap, cursor;
    Py_ssize_t total, pos;
    Py_UCS4 maxchar;
    PyObject *out;
    int kind;
    void *data;
} Nested;

static inline int
np_add(Nested *p, Py_ssize_t n)
{
    if (n < 0 || n > PY_SSIZE_T_MAX-p->total) return 0;
    p->total += n;
    return 1;
}

static int
np_grow(Nested *p)
{
    if (p->capacity >= NP_LIMIT) return 0;
    size_t bytes = 2*p->capacity*sizeof(uint16_t);
    uint16_t *buf;
    if (p->ops == p->local) {
        buf = PyMem_Malloc(bytes);
        if (buf) memcpy(buf,p->local,sizeof(p->local));
    }
    else buf = PyMem_Realloc(p->ops,bytes);
    if (!buf) return 0;
    p->capacity *= 2;
    p->ops = buf;
    return 1;
}

static int
np_leaf(Nested *p, PyObject *v, int key)
{
    Py_ssize_t size;
    unsigned op;
    if (p->count == p->capacity && !np_grow(p)) return 0;
    if (PyUnicode_CheckExact(v)) {
        NPString *entry = &p->cache[((uintptr_t)v >> 6) & 31];
        if (entry->source == v) {
            size = entry->length;
            op = entry->op;
        }
        else {
            int kind = PyUnicode_KIND(v);
            Py_ssize_t n = PyUnicode_GET_LENGTH(v);
            if (n > (PY_SSIZE_T_MAX-2)/12) return 0;
            if (!p->w.ascii_only)
                p->maxchar = Py_MAX(p->maxchar,PyUnicode_MAX_CHAR_VALUE(v));
            p->w.pending = 0;
            if (kind == PyUnicode_1BYTE_KIND)
                size = vsize(&p->w,PyUnicode_1BYTE_DATA(v),n,p->w.ascii_only);
            else if (p->w.ascii_only)
                size = json_ascii_escaped_size(PyUnicode_DATA(v),kind,n);
            else
                size = escape_size(PyUnicode_DATA(v),kind,n);
            op = size == n+2 ? 0 : !p->w.pending ? 1 : 2+p->w.usedm;
            p->w.usedm += p->w.pending;
            *entry = (NPString){v,size,(uint16_t)op};
        }
    }
    else {
        if (key && !np_add(p,2)) return 0;
        if (v == Py_None) { op = SP_NULL; size = 4; }
        else if (v == Py_True) { op = SP_TRUE; size = 4; }
        else if (v == Py_False) { op = SP_FALSE; size = 5; }
        else if (PyLong_CheckExact(v) && _PyLong_NumBits(v) <= 64) {
            PyLongObject *x = (PyLongObject *)v;
            size = wide_digits(scalar_wide(x)) + _PyLong_IsNegative(x);
            op = SP_WIDE + size;
        }
        else {
            if (!scalar_supported(v,p->enc->allow_nan)) return 0;
            size = scalar_number(v,&p->numbers,&p->used,&p->cap);
            if (size < 0) return 0;
            op = SP_NUMBER + size;
        }
    }
    p->ops[p->count++] = (uint16_t)op;
    return np_add(p,size);
}

static int
np_visit(Nested *p, PyObject *v, int depth)
{
    int dict = PyDict_CheckExact(v);
    if (!dict && !PyList_CheckExact(v) && !PyTuple_CheckExact(v))
        return np_leaf(p,v,0);
    if (depth >= NP_DEPTH) return 0;
    for (int i=0; i<depth; i++)
        if (p->active[i] == v) return 0;  // let the encoder report cycles
    p->active[depth] = v;
    Py_ssize_t n = dict ? PyDict_GET_SIZE(v) : PySequence_Fast_GET_SIZE(v);
    if (!np_add(p,2)) return 0;
    if (!n) return 1;
    Py_ssize_t sep = PyUnicode_GET_LENGTH(p->enc->item_separator);
    if (sep && n-1 > (PY_SSIZE_T_MAX-p->total)/sep) return 0;
    p->total += (n-1)*sep;
    if (_Py_EnterRecursiveCall(" while encoding a JSON object")) return 0;
    int ok = 1;
    if (dict) {
        PyObject *k,*value;
        Py_ssize_t pos = 0;
        while (PyDict_Next(v,&pos,&k,&value)) {
            if (!np_leaf(p,k,1) ||
                !np_add(p,PyUnicode_GET_LENGTH(p->enc->key_separator)) ||
                !np_visit(p,value,depth+1)) { ok=0; break; }
        }
    }
    else {
        PyObject **items = PySequence_Fast_ITEMS(v);
        for (Py_ssize_t i=0; i<n; i++)
            if (!np_visit(p,items[i],depth+1)) { ok=0; break; }
    }
    _Py_LeaveRecursiveCall();
    return ok;
}

static inline void
np_char(Nested *p, Py_UCS4 c)
{
    PyUnicode_WRITE(p->kind,p->data,p->pos,c);
    p->pos++;
}

static inline void
np_bytes(Nested *p, const void *src, Py_ssize_t n)
{
    if (p->kind == PyUnicode_1BYTE_KIND) {
        Py_UCS1 *dst = (Py_UCS1 *)p->data + p->pos;
        if (n == 2) memcpy(dst,src,2);
        else memcpy(dst,src,n);
        p->pos += n;
    }
    else {
        const Py_UCS1 *s = src;
        for (Py_ssize_t i=0; i<n; i++) np_char(p,s[i]);
    }
}

static inline void
np_sep(Nested *p, PyObject *s)
{
    np_bytes(p,PyUnicode_1BYTE_DATA(s),PyUnicode_GET_LENGTH(s));
}

static void
np_emit_leaf(Nested *p, PyObject *v, int key)
{
    unsigned op = p->ops[p->index++];
    if (op < SP_NULL) {
        if (op) {
            const uint64_t *saved = op == 1 ? NULL : p->w.arena+(op-2);
            p->pos = json_emit_escape(p->out,p->pos,v,p->w.ascii_only,saved);
        }
        else {
            np_char(p,'"');
            Py_ssize_t n = PyUnicode_GET_LENGTH(v);
            int kind = PyUnicode_KIND(v);
            if (kind == p->kind) {
                memcpy((char *)p->data+p->pos*kind,PyUnicode_DATA(v),n*kind);
                p->pos += n;
            }
            else {
                for (Py_ssize_t i=0; i<n; i++)
                    np_char(p,PyUnicode_READ(kind,PyUnicode_DATA(v),i));
            }
            np_char(p,'"');
        }
        return;
    }
    if (key) np_char(p,'"');
    if (op >= SP_NUMBER) {
        size_t n = op-SP_NUMBER;
        np_bytes(p,p->numbers+p->cursor,n);
        p->cursor += n;
    }
    else if (op >= SP_WIDE) {
        PyLongObject *x = (PyLongObject *)v;
        Py_UCS1 buf[21];
        int len = op-SP_WIDE;
        if (_PyLong_IsNegative(x)) buf[0]='-';
        write_wide(buf+len,scalar_wide(x));
        np_bytes(p,buf,len);
    }
    else if (op == SP_NULL) np_bytes(p,"null",4);
    else if (op == SP_TRUE) np_bytes(p,"true",4);
    else np_bytes(p,"false",5);
    if (key) np_char(p,'"');
}

static void
np_emit(Nested *p, PyObject *v)
{
    if (PyDict_CheckExact(v)) {
        Py_ssize_t pos=0;
        PyObject *k,*value;
        int first=1;
        np_char(p,'{');
        while (PyDict_Next(v,&pos,&k,&value)) {
            if (!first) np_sep(p,p->enc->item_separator);
            first=0;
            np_emit_leaf(p,k,1);
            np_sep(p,p->enc->key_separator);
            np_emit(p,value);
        }
        np_char(p,'}');
    }
    else if (PyList_CheckExact(v) || PyTuple_CheckExact(v)) {
        np_char(p,'[');
        Py_ssize_t n=PySequence_Fast_GET_SIZE(v);
        PyObject **items=PySequence_Fast_ITEMS(v);
        for (Py_ssize_t i=0; i<n; i++) {
            if (i) np_sep(p,p->enc->item_separator);
            np_emit(p,items[i]);
        }
        np_char(p,']');
    }
    else np_emit_leaf(p,v,0);
}

static PyObject *
nested_plan(PyEncoderObject *enc, PyObject *v)
{
    Nested p = {.enc=enc, .maxchar=127, .capacity=128,
                .w={.plan_first=1,.ascii_only=enc->fast_encode==write_escaped_ascii}};
    p.ops = p.local;
    if (np_visit(&p,v,0)) {
        p.out = PyUnicode_New(p.total,p.maxchar);
        if (p.out) {
            p.data = PyUnicode_DATA(p.out);
            p.kind = PyUnicode_KIND(p.out);
            np_emit(&p,v);
            assert(p.pos==p.total && p.index==p.count && p.cursor==p.used);
        }
    }
    if (p.ops != p.local) PyMem_Free(p.ops);
    PyMem_Free(p.numbers);
    PyMem_Free(p.w.arena);
    return p.out;
}
