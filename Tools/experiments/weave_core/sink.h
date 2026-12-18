/* Bridge integer row producers to the same writers as JSON and CSV.
 * The caller keeps the immutable program and spec alive until finish. */
#ifdef Py_GIL_DISABLED
#error "Weave Core v1 requires a GIL build"
#endif
typedef struct {
    enum { SUMS, TEXT_OUT, NUMERIC } kind;
    union { Output text; Matrix matrix; };
} Sink;

static int
bind_sink(Sink *s, Program *p, PyObject *spec)
{
    if (spec == Py_None) return 0;
    if (PyTuple_CheckExact(spec)) {
        Py_ssize_t n = PyTuple_GET_SIZE(spec);
        if (n == 3 || n == 4) {
            PyObject *keys = PyTuple_GET_ITEM(spec, n == 3 ? 1 : 0);
            /* These producers have no raw text spans. */
            if (PyTuple_CheckExact(keys) && PyTuple_GET_SIZE(keys) == 0) {
                if (n == 3) {
                    if (open_output(&s->text, spec, p, NULL) < 0) return -1;
                    s->kind = TEXT_OUT;
                }
                else {
                    if (open_matrix(&s->matrix, spec, p, NULL) < 0) return -1;
                    s->kind = NUMERIC;
                }
                return 0;
            }
        }
    }
    PyErr_SetString(PyExc_ValueError, "expected integer result sink");
    return -1;
}

static int
accept(Sink *s, Row *r)
{
    if (s->kind == NUMERIC) return emit_matrix(&s->matrix, r);
    if (s->kind == TEXT_OUT) return emit_row(&s->text, r);
    return reduce_row(r);
}

static void
discard(Sink *s)
{
    if (s->kind == TEXT_OUT) json_writer_discard(&s->text.writer);
    if (s->kind == NUMERIC) Py_DECREF(s->matrix.buffer);
    s->kind = SUMS;
}

static PyObject *
finish(Sink *s, Row *r)
{
    int kind = s->kind;
    s->kind = SUMS;  /* finish functions consume their buffers on error too */
    if (kind == NUMERIC) return finish_matrix(&s->matrix);
    if (kind == TEXT_OUT) return finish_output(&s->text);
    return finish_row_sums(r);
}

static PyObject *
records(PyObject *module, PyObject *args)
{
    PyObject *owner, *rows, *spec;
    if (!PyArg_ParseTuple(args, "OOO", &owner, &rows, &spec)) return NULL;
    Program *p = PyCapsule_GetPointer(owner, PROGRAM);
    if (!p) return NULL;
    if (!p->flat || !(PyList_CheckExact(rows) || PyTuple_CheckExact(rows)))
        Py_RETURN_NOTIMPLEMENTED;
    Sink sink = {0};
    if (bind_sink(&sink, p, spec) < 0) return NULL;
    /* A single unconditional destination gives one result per input.
       Restrict preallocation to the case where cardinality is proven. */
    if (sink.kind == NUMERIC && sink.matrix.stride && p->outputs == 1 && p->roots[0] == 1) {
        Py_ssize_t n = PySequence_Fast_GET_SIZE(rows);
        Py_ssize_t stride = sink.matrix.stride;
        if (n > PY_SSIZE_T_MAX / stride) goto decline;
        if (PyByteArray_Resize(sink.matrix.buffer, n * stride) < 0)
            goto decline;
    }
    Row row OWN_ROW = {.p=p};
    Py_ssize_t slots[DEMAND_SLOTS] = {0};
    for (Py_ssize_t i = 0; i < PySequence_Fast_GET_SIZE(rows); i++) {
        PyObject *item = PySequence_Fast_GET_ITEM(rows, i);
        if (!PyDict_CheckExact(item)) goto decline;
        PyDictObject *d = (PyDictObject *)item;
        if (!DK_IS_UNICODE(d->ma_keys)) goto decline;
        PyDictUnicodeEntry *entries = DK_UNICODE_ENTRIES(d->ma_keys);
        reset_row(&row);
        for (int j = 1; j < p->count; j++) {
            State *field = &p->states[j];
            int k = field->slot;
            Py_ssize_t pos = slots[k];
            if (pos >= d->ma_keys->dk_nentries || entries[pos].me_key != field->key) {
                pos = _PyDict_LookupIndex(d, field->key);
                if (pos < 0) goto decline;
                slots[k] = pos;
            }
            if (d->ma_values && pos >= d->ma_values->capacity) goto decline;
            PyObject *v = d->ma_values ? d->ma_values->values[pos] : entries[pos].me_value;
#ifdef WEAVE_LIST_OUTPUT
            if (v && PyBool_Check(v) && (p->tests & BIT(k))) {
                if (sink.kind == NUMERIC && sink.matrix.item < 0) sink.matrix.original[k] = v;
                put_integer(&row, k, v == Py_True);
                continue;
            }
            if (sink.kind == NUMERIC && sink.matrix.item < 0) {
                sink.matrix.original[k] = v;
            }
#endif
            if (!v || !PyLong_CheckExact(v)) goto decline;
            if (p->checks & BIT(k)) {
                if (!valid_long((PyLongObject *)v)) goto decline;
                mark_checked(&row, k);
                continue;
            }
            if (_PyLong_IsCompact((PyLongObject *)v)) {
                put_integer(&row, k, _PyLong_CompactValue((PyLongObject *)v));
                continue;
            }
            int overflow;
            long long x = PyLong_AsLongLongAndOverflow(v, &overflow);
            if (overflow || PyErr_Occurred()) goto decline;
            put_integer(&row, k, x);
        }
        if (accept(&sink, &row) <= 0) goto decline;
    }
    return finish(&sink, &row);
decline:
    discard(&sink);
    if (PyErr_Occurred()) return NULL;
    Py_RETURN_NOTIMPLEMENTED;
}
