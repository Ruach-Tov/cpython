static inline int
operand(PyObject *text, const char *bounds, Number *value)
{
    int64_t x;
    int neg;
    if (!read_bound(text,bounds,&x,&neg)) return 0;
    int exponent = 0;
    while (x && x%10==0) {
        x /= 10;
        exponent++;
    }
    *value = (Number){x,exponent,neg,1};
    return 1;
}

/* Caller holds the GIL. No borrowed row value escapes the validation loop.
 * Only exact strings are inspected, with no callbacks before arithmetic. */
static PyObject *
fused(PyObject *self, PyObject *row)
{
    PyObject *keys = PyTuple_GET_ITEM(self,2);
    PyObject *bounds = PyTuple_GET_ITEM(self,3);
    PyObject *spec = PyTuple_GET_ITEM(self,5);
    Py_ssize_t n = PyTuple_GET_SIZE(keys);
    if (!PyDict_CheckExact(row) || PyDict_GET_SIZE(row)!=n) goto miss;
    Py_ssize_t pos = 0;
    PyObject *key, *v;
    Number values[16];
    if (PyTuple_GET_SIZE(self)==8) {
        const unsigned char *slots = (const unsigned char *)
            PyBytes_AS_STRING(PyTuple_GET_ITEM(self,7));
        unsigned seen = 0;
        while (PyDict_Next(row,&pos,&key,&v)) {
            if (!PyUnicode_CheckExact(key)) goto miss;
            unsigned index = (unsigned)PyObject_Hash(key) & 63;
            int i;
            for (;;) {
                if (!slots[index]) goto miss;
                i = slots[index]-1;
                PyObject *expected = PyTuple_GET_ITEM(keys,i);
                if (key==expected || PyUnicode_Equal(key,expected)) break;
                index = (index+1)&63;
            }
            seen |= 1u<<i;
            if (!operand(v,PyBytes_AS_STRING(bounds)+25*i,&values[i])) goto miss;
        }
        if (seen != (1u<<n)-1) goto miss;
    }
    else {
        /* Two-pass control, also useful for quantifying the lookup cost. */
        while (PyDict_Next(row,&pos,&key,NULL)) {
            if (!PyUnicode_CheckExact(key)) goto miss;
        }
        for (Py_ssize_t i=0; i<n; i++) {
            v = PyDict_GetItemWithError(row,PyTuple_GET_ITEM(keys,i));
            if (!v) {
                if (PyErr_Occurred()) return NULL;
                goto miss;
            }
            if (!operand(v,PyBytes_AS_STRING(bounds)+25*i,&values[i])) goto miss;
        }
    }
    PyObject *words = PyTuple_GET_ITEM(spec,0);
    int size = (int)PyBytes_GET_SIZE(words);
    int sink = (int)PyLong_AsLong(PyTuple_GET_ITEM(spec,2));
    if (PyErr_Occurred()) return NULL;
    Number stack[31];
    Saved saved;
    saved.count = 0;
    int top = 0;
    int pc = execute(0,(const unsigned char *)PyBytes_AS_STRING(words),size,0,
                     row,keys,stack,&top,&saved,values);
    if (pc!=size/2 || top!=1 || stack[0].denominator!=1) goto miss;
    Number result = stack[0];
    if (sink==RATIONAL ||
        (sink==BINARY32 && (result.exponent < -18 || result.exponent > 18)))
        return resume(PyTuple_GET_ITEM(self,1),row,pc,stack,top);
    if (sink==BINARY32) return binary32(result);
    return render(result,sink);
miss:
    return evaluate(self,NULL,PyTuple_GET_ITEM(self,0),row,PyTuple_GET_ITEM(self,4),1);
}

static PyMethodDef fused_call = {"fused",fused,METH_O,NULL};

static int
valid_fused_spec(PyObject *spec, PyObject *keys)
{
    if (!PyTuple_CheckExact(spec) || PyTuple_GET_SIZE(spec)!=3 ||
        PyTuple_GET_ITEM(spec,1)!=keys) return 0;
    PyObject *words = PyTuple_GET_ITEM(spec,0);
    PyObject *sink = PyTuple_GET_ITEM(spec,2);
    if (!PyBytes_CheckExact(words) || !PyLong_CheckExact(sink)) return 0;
    long kind = PyLong_AsLong(sink);
    Py_ssize_t size = PyBytes_GET_SIZE(words);
    if (kind<TEXT || kind>JSON || !size || size%2 || size>62) return 0;
    for (Py_ssize_t i=0;i<size;i+=2) {
        int op = (unsigned char)PyBytes_AS_STRING(words)[i] & ~SAVE;
        if (op!=LOAD && op!=ADD && op!=MUL && op<REUSE) return 0;
    }
    return 1;
}

static PyObject *
bind_fused(PyObject *args, PyObject *keys)
{
    /* One-based indices. At most sixteen occupied slots, so even
     * colliding and missing keys always reach an empty slot. */
    unsigned char slots[64] = {0};
    for (int i=0; i<PyTuple_GET_SIZE(keys); i++) {
        Py_hash_t hash = PyObject_Hash(PyTuple_GET_ITEM(keys,i));
        if (hash == -1) return NULL;
        unsigned index = (unsigned)hash & 63;
        while (slots[index]) index = (index+1)&63;
        slots[index] = i+1;
    }
    PyObject *table = PyBytes_FromStringAndSize((char *)slots,64);
    if (!table) return NULL;
    PyObject *state = PyTuple_Pack(8,PyTuple_GET_ITEM(args,0),PyTuple_GET_ITEM(args,1),
        keys,PyTuple_GET_ITEM(args,3),PyTuple_GET_ITEM(args,4),PyTuple_GET_ITEM(args,5),
        PyTuple_GET_ITEM(args,6),table);
    Py_DECREF(table);
    if (!state) return NULL;
    PyObject *fn = PyCFunction_New(&fused_call,state);
    Py_DECREF(state);
    return fn;
}
