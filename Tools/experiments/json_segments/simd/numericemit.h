static inline void
np_emit_float(Nested *p, PyObject *v)
{
#if DEFER_FLOAT
    if (p->kind == PyUnicode_1BYTE_KIND) {
        p->pos += json_decimal(PyFloat_AS_DOUBLE(v),(char *)p->data+p->pos);
    }
    else {
        char buf[32];
        int n = json_decimal(PyFloat_AS_DOUBLE(v),buf);
        np_bytes(p,buf,n);
    }
#endif
}

static void
np_emit_run(Nested *p, PyObject *seq, int op)
{
    PyObject **items = PySequence_Fast_ITEMS(seq);
    Py_ssize_t n = PySequence_Fast_GET_SIZE(seq);
    for (Py_ssize_t i=0; i<n; i++) {
        if (i) np_sep(p,p->enc->item_separator);
        PyObject *v = items[i];
        if (op == RUN_INT) {
            PyLongObject *x = (PyLongObject *)v;
            uint64_t mag = scalar_wide(x);
            int digits = wide_digits(mag);
            if (_PyLong_IsNegative(x)) np_char(p,'-');
            if (p->kind == PyUnicode_1BYTE_KIND) {
                p->pos += digits;
                write_wide((Py_UCS1 *)p->data+p->pos,mag);
            }
            else {
                Py_UCS1 buf[20];
                write_wide(buf+digits,mag);
                np_bytes(p,buf,digits);
            }
        }
        else if (op == RUN_FLOAT) np_emit_float(p,v);
        else if (v == Py_True) np_bytes(p,"true",4);
        else if (v == Py_False) np_bytes(p,"false",5);
        else np_bytes(p,"null",4);
    }
}
