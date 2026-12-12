// Each instruction still occupies one uint16_t. SP_FLOAT is outside the
// staged number length range. A run replaces all the leaves of one array.
enum { SP_FLOAT = 21500, RUN_INT = 24000, RUN_COMPACT, RUN_BOOL, RUN_FLOAT, RUN_NULL };
enum { RUN_MIN = 16 };
#if DEFER_FLOAT
extern int json_decimal(double value, char *out);
#endif

static inline int
numeric_type(PyObject *v)
{
    if (PyLong_CheckExact(v)) return RUN_INT;
    if (PyBool_Check(v)) return RUN_BOOL;
    if (v == Py_None) return RUN_NULL;
#if DEFER_FLOAT
    if (PyFloat_CheckExact(v)) return RUN_FLOAT;
#endif
    return 0;
}

static int
numeric_kind(PyObject *seq, int allow_nan)
{
#if ARRAY_RUNS
    Py_ssize_t n = PySequence_Fast_GET_SIZE(seq);
    if (n < RUN_MIN) return 0;
    PyObject **items = PySequence_Fast_ITEMS(seq);
    PyTypeObject *type = Py_TYPE(items[0]);
    int op = numeric_type(items[0]);
    if (!op || Py_TYPE(items[n-1]) != type) return 0;
    int compact = op == RUN_INT;
    for (Py_ssize_t i=0; i<n; i++) {
        PyObject *v = items[i];
        if (Py_TYPE(v) != type) return 0;
        if (op == RUN_INT && !_PyLong_IsCompact((PyLongObject *)v)) {
            compact = 0;
            if (_PyLong_NumBits(v) > 64) return 0;
        }
        if (op == RUN_FLOAT && !allow_nan && !isfinite(PyFloat_AS_DOUBLE(v))) return 0;
    }
    return compact ? RUN_COMPACT : op;
#else
    return 0;
#endif
}
