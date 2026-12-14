/* No pointer to a value is stored in the program. Read from the live
 * dict under np_visit's GIL, lifetime and no-callback constraints. */
typedef struct {
    PyDictUnicodeEntry *entries;
    PyDictValues *split;
    PyDictKeyEntry *general;
} RecordSource;

static inline RecordSource
record_source(PyObject *row)
{
    PyDictObject *d = (PyDictObject *)row;
    if (!DK_IS_UNICODE(d->ma_keys))
        return (RecordSource){.general = DK_ENTRIES(d->ma_keys)};
    return (RecordSource){.entries = DK_UNICODE_ENTRIES(d->ma_keys),
                          .split = d->ma_values};
}

static inline PyObject *
record_load(RecordSource src, RecordOp op)
{
    unsigned slot = op.slot;
    if (src.general) return src.general[slot].me_value;
    return src.split ? src.split->values[slot] : src.entries[slot].me_value;
}

/* In a combined table the compiled slots increase strictly. Finding
 * width live matches therefore proves both completeness and order, even
 * with deleted entries. In split tables order belongs to each instance. */
static int
record_matches(RecordPlan *r, PyObject *row, PyObject **keys, PyDictObject *first)
{
    if (!PyDict_CheckExact(row) || PyDict_GET_SIZE(row) != r->width)
        return 0;
    PyDictObject *d = (PyDictObject *)row;
    if (d->ma_keys->dk_kind != first->ma_keys->dk_kind ||
        !!d->ma_values != !!first->ma_values)
        return 0;
    RecordSource src = record_source(row);
    if (src.split) {
        const uint8_t *order = get_insertion_order_array(src.split);
        for (Py_ssize_t j = 0; j < r->width; j++) {
            unsigned slot = r->op[j].slot;
            if (order[j] != slot || src.entries[slot].me_key != keys[j])
                return 0;
        }
    }
    else {
        if (r->op[r->width-1].slot >= d->ma_keys->dk_nentries)
            return 0;
        for (Py_ssize_t j = 0; j < r->width; j++) {
            unsigned slot = r->op[j].slot;
            PyObject *key = src.general ? src.general[slot].me_key :
                                          src.entries[slot].me_key;
            if (key != keys[j])
                return 0;
        }
    }
    return 1;
}

/* A prefix includes the opening brace or delimiter and the entire
 * quoted key with its separator. Admit only unescaped ASCII keys. */
static RecordPlan *
record_plan(Nested *p, PyObject *seq, PyObject **rows, Py_ssize_t n)
{
    if (!PyDict_CheckExact(rows[0])) return NULL;
    Py_ssize_t width = PyDict_GET_SIZE(rows[0]);
    if (width < 2 || width > RECORD_FIELDS || n > NP_LIMIT / width ||
        !PyDict_CheckExact(rows[1]) || PyDict_GET_SIZE(rows[1]) != width)
        return NULL;
    PyDictObject *first = (PyDictObject *)rows[0];
    const uint8_t *order = first->ma_values ?
        get_insertion_order_array(first->ma_values) : NULL;
    PyObject *keys[RECORD_FIELDS];
    RecordPlan *r = PyMem_Malloc(sizeof(*r));
    if (!r) return NULL;
    r->width = width;
    r->sequence = seq;
    PyObject *sep = p->enc->item_separator, *colon = p->enc->key_separator;
    Py_ssize_t a = PyUnicode_GET_LENGTH(sep), b = PyUnicode_GET_LENGTH(colon);
    Py_ssize_t pos = 0, used = 0;
    for (Py_ssize_t j = 0; j < width; j++) {
        PyObject *k;
        if (!PyDict_Next(rows[0], &pos, &k, NULL) ||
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
        Py_ssize_t slot = order ? order[j] : pos - 1;
        if (slot < 0 || slot > UINT16_MAX) goto miss;
        r->op[j] = (RecordOp){(uint16_t)slot, (uint16_t)used};
    }
    r->count = 1;
    for (Py_ssize_t i = 1; i < n; i++) {
        if (!record_matches(r, rows[i], keys, first)) break;
        r->count++;
    }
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
    if (depth >= NP_DEPTH || !np_add(p, n*(1+r->op[width-1].end))) return 0;
    for (Py_ssize_t i = 0; i < n; i++) {
        for (int j = 0; j < depth; j++)
            if (p->active[j] == rows[i]) return 0;
        p->active[depth] = rows[i];
        if (_Py_EnterRecursiveCall(" while encoding a JSON object")) return 0;
        RecordSource src = record_source(rows[i]);
        int ok = 1;
        for (Py_ssize_t j = 0; j < width; j++) {
            if (!np_visit(p, record_load(src, r->op[j]), depth+1)) {
                ok = 0;
                break;
            }
        }
        _Py_LeaveRecursiveCall();
        if (!ok) return 0;
    }
    return 1;
}
