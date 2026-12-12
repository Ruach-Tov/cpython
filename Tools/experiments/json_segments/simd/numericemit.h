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
    Py_ssize_t previous = 0;
    for (Py_ssize_t i=0; i<n; i++) {
        if (i) np_sep(p,p->enc->item_separator);
        PyObject *v = items[i];
        if (op == RUN_COMPACT) {
            int32_t x = (int32_t)_PyLong_CompactValue((PyLongObject *)v);
            uint32_t mag = scalar_magnitude(x);
            if (x < 0) np_char(p,'-');
            if (mag < 10) np_char(p,'0'+mag);
            else {
                Py_UCS1 buf[10];
                int digits = scalar_digits(mag);
                write_wide(buf+digits,mag);
                np_bytes(p,buf,digits);
            }
        }
        else if (op == RUN_INT) {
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
        else if (op == RUN_FLOAT) {
            Py_ssize_t start = p->pos;
            if (i && v == items[i-1]) {
                Py_ssize_t len = start - PyUnicode_GET_LENGTH(p->enc->item_separator) - previous;
                char *base = p->data;
                memcpy(base+start*p->kind,base+previous*p->kind,len*p->kind);
                p->pos += len;
            }
            else np_emit_float(p,v);
            previous = start;
        }
        else if (v == Py_True) np_bytes(p,"true",4);
        else if (v == Py_False) np_bytes(p,"false",5);
        else np_bytes(p,"null",4);
    }
}
