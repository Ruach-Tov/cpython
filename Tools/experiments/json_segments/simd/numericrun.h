// Separators and brackets are sized by np_visit. One uint16_t describes
// every scalar in this array. No array of lengths or staged numeric text.
static int
np_run_size(Nested *p, PyObject *seq, int op)
{
    if (p->count == p->capacity && !np_grow(p)) return 0;
    p->ops[p->count++] = op;
    PyObject **items = PySequence_Fast_ITEMS(seq);
    Py_ssize_t n = PySequence_Fast_GET_SIZE(seq);
    int len = 0;
    for (Py_ssize_t i=0; i<n; i++) {
        PyObject *v = items[i];
        if (i && items[i-1] == v) {
            if (!np_add(p,len)) return 0;
            continue;
        }
        if (op == RUN_COMPACT) {
            int32_t x = (int32_t)_PyLong_CompactValue((PyLongObject *)v);
            len = scalar_digits(scalar_magnitude(x)) + (x < 0);
        }
        else if (op == RUN_INT) {
            PyLongObject *x = (PyLongObject *)v;
            len = wide_digits(scalar_wide(x)) + _PyLong_IsNegative(x);
        }
#if DEFER_FLOAT
        else if (op == RUN_FLOAT) len = json_decimal(PyFloat_AS_DOUBLE(v),NULL);
#endif
        else len = v == Py_False ? 5 : 4;
        if (!np_add(p,len)) return 0;
    }
    return 1;
}
