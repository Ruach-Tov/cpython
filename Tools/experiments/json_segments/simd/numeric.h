// New instruction values use the existing uint16_t format.
enum { SP_FLOAT = 21000 + 64, RUN_INT = 24000, RUN_BOOL, RUN_FLOAT, RUN_NULL };
#if DEFER_FLOAT
extern int json_decimal(double value, char *out);
#endif

// Only exact builtins may be replayed without a callback. Detect a
// homogeneous array before committing to its instruction.
static int
numeric_kind(PyObject *seq, int allow_nan)
{
#if ARRAY_RUNS
    Py_ssize_t n = PySequence_Fast_GET_SIZE(seq);
    if (n < 16) return 0;
    PyObject **items = PySequence_Fast_ITEMS(seq);
    PyTypeObject *type = Py_TYPE(items[0]);
    if (Py_TYPE(items[n-1]) != type) return 0;
    int op;
    if (type == &PyLong_Type) op = RUN_INT;
    else if (type == &PyBool_Type) op = RUN_BOOL;
    else if (items[0] == Py_None) op = RUN_NULL;
#if DEFER_FLOAT
    else if (type == &PyFloat_Type) op = RUN_FLOAT;
#endif
    else return 0;
    for (Py_ssize_t i=0; i<n; i++) {
        PyObject *v = items[i];
        if (Py_TYPE(v) != type) return 0;
        if (op == RUN_INT && _PyLong_NumBits(v) > 64) return 0;
        if (op == RUN_FLOAT && !allow_nan && !isfinite(PyFloat_AS_DOUBLE(v))) return 0;
    }
    return op;
#endif
    return 0;
}
