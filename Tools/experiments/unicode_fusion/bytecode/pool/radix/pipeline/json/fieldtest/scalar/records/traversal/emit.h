static void np_emit(Nested *, PyObject *);

static void
record_emit(Nested *p, RecordPlan *r, Py_ssize_t n)
{
    /* An aliased sequence may occur again with an ordinary plan. */
    PyObject **rows = PySequence_Fast_ITEMS(r->sequence);
    r->sequence = NULL;
    for (Py_ssize_t i = 0; i < n; i++) {
        if (i) np_sep(p, p->enc->item_separator);
        RecordSource src = record_source(rows[i]);
        int start = 0;
        for (Py_ssize_t j = 0; j < r->width; j++) {
            RecordOp op = r->op[j];
            int end = op.end;
            np_bytes(p, r->text + start, end - start);
            start = end;
            np_emit(p, record_load(src, op));
        }
        np_char(p, '}');
    }
}
