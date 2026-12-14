/* A prefix includes the opening brace or delimiter and the entire
 * quoted key with its separator. Admit only unescaped ASCII keys. */
static RecordPlan *
record_plan(Nested *p, PyObject *seq, PyObject **rows, Py_ssize_t n)
{
    if (!PyDict_CheckExact(rows[0])) return NULL;
    Py_ssize_t width = PyDict_GET_SIZE(rows[0]);
    if (width < 2 || width > RECORD_FIELDS || n > RECORD_SLOTS / width ||
        !PyDict_CheckExact(rows[1]) || PyDict_GET_SIZE(rows[1]) != width)
        return NULL;
    PyObject *keys[RECORD_FIELDS];
    RecordPlan *r = PyMem_Malloc(sizeof(*r) + n*width*sizeof(PyObject *));
    if (!r) return NULL;
    r->width = width;
    r->sequence = seq;
    PyObject *sep = p->enc->item_separator, *colon = p->enc->key_separator;
    Py_ssize_t a = PyUnicode_GET_LENGTH(sep), b = PyUnicode_GET_LENGTH(colon);
    Py_ssize_t pos = 0, used = 0;
    for (Py_ssize_t j = 0; j < width; j++) {
        PyObject *k;
        if (!PyDict_Next(rows[0], &pos, &k, &r->values[j]) ||
            !PyUnicode_CheckExact(k) || !PyUnicode_IS_ASCII(k)) goto miss;
        keys[j] = k;
        Py_ssize_t len = PyUnicode_GET_LENGTH(k);
        const Py_UCS1 *s = PyUnicode_1BYTE_DATA(k);
        if (a > 512 || b > 512 || len > 512 ||
            used + (j ? a : 1) + len + 2 + b > 512) goto miss;
        for (Py_ssize_t i = 0; i < len; i++)
            if (s[i] < 32 || s[i] >= 127 || s[i] == '"' || s[i] == '\\')
                goto miss;
        if (j) {
            memcpy(r->text + used, PyUnicode_1BYTE_DATA(sep), a);
            used += a;
        }
        else r->text[used++] = '{';
        r->text[used++] = '"';
        memcpy(r->text + used, s, len);
        used += len;
        r->text[used++] = '"';
        memcpy(r->text + used, PyUnicode_1BYTE_DATA(colon), b);
        used += b;
        r->end[j] = (unsigned short)used;
    }
    r->count = 1;
    for (Py_ssize_t i = 1; i < n; i++) {
        PyObject *row = rows[i], *key;
        if (!PyDict_CheckExact(row) || PyDict_GET_SIZE(row) != width) goto done;
        pos = 0;
        for (Py_ssize_t j = 0; j < width; j++)
            if (!PyDict_Next(row, &pos, &key, &r->values[i*width+j]) ||
                key != keys[j]) goto done;
        r->count++;
    }
done:
    if (r->count >= 4) return r;
miss:
    PyMem_Free(r);
    return NULL;
}

static int np_visit(Nested *, PyObject *, int);

static int
record_size(Nested *p, RecordPlan *r, PyObject **rows, Py_ssize_t n, int depth)
{
    Py_ssize_t width = r->width;
    if (depth >= NP_DEPTH || !np_add(p, n*(1+r->end[width-1]))) return 0;
    for (Py_ssize_t i = 0; i < n; i++) {
        for (int j = 0; j < depth; j++)
            if (p->active[j] == rows[i]) return 0;
        p->active[depth] = rows[i];
        if (_Py_EnterRecursiveCall(" while encoding a JSON object")) return 0;
        int ok = 1;
        for (Py_ssize_t j = 0; j < width; j++) {
            if (!np_visit(p, r->values[i*width+j], depth+1)) {
                ok = 0;
                break;
            }
        }
        _Py_LeaveRecursiveCall();
        if (!ok) return 0;
    }
    return 1;
}
