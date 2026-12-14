static void np_emit(Nested *, PyObject *);

static void
record_emit(Nested *p, RecordPlan *r, Py_ssize_t n)
{
    /* An aliased sequence may occur again with an ordinary plan. */
    r->sequence = NULL;
    PyObject **values = r->values;
    for (Py_ssize_t i = 0; i < n; i++) {
        if (i) np_sep(p, p->enc->item_separator);
        int start = 0;
        for (Py_ssize_t j = 0; j < r->width; j++) {
            int end = r->end[j];
            np_bytes(p, r->text + start, end - start);
            start = end;
            np_emit(p, *values++);
        }
        np_char(p, '}');
    }
}
