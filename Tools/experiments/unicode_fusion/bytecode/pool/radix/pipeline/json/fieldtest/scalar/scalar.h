/* Exact JSON atoms have no children and cannot call the Python default.
 * Preserve the one-chunk protocol used by JSONEncoder.iterencode. */
static PyObject *
scalar_root(PyEncoderObject *self, PyObject *obj)
{
    PyObject *text;
    if (obj == Py_None || PyBool_Check(obj)) {
        PyObject *literal = obj == Py_None ? &_Py_ID(null) :
                            obj == Py_True ? &_Py_ID(true) : &_Py_ID(false);
        return PyTuple_Pack(1, literal);
    }
    if (PyLong_CheckExact(obj)) {
        if (_PyLong_NumBits(obj) > 64) {
            /* Preserve the interpreter's decimal digit limit. */
            text = PyLong_Type.tp_repr(obj);
        }
        else {
            PyLongObject *x = (PyLongObject *)obj;
            uint64_t mag = scalar_wide(x);
            int neg = _PyLong_IsNegative(x);
            int n = wide_digits(mag) + neg;
            text = PyUnicode_New(n, 127);
            if (!text) return NULL;
            Py_UCS1 *p = PyUnicode_1BYTE_DATA(text);
            if (neg) p[0] = '-';
            write_wide(p+n, mag);
        }
    }
    else if (PyFloat_CheckExact(obj)) {
        double x = PyFloat_AS_DOUBLE(obj);
        if (isfinite(x)) {
            /* At most 17 significant digits, sign, point and exponent. */
            char tmp[64];
            int n = json_decimal(x, tmp);
            text = PyUnicode_FromStringAndSize(tmp, n);
        }
        else {
            text = encoder_encode_float(self, obj);
        }
    }
    else return NULL;
    if (!text) return NULL;
    PyObject *out = PyTuple_Pack(1, text);
    Py_DECREF(text);
    return out;
}
