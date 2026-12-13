/* One-sided proof for a join of standard str() conversions. GIL build only. */
#include <Python.h>
#ifdef Py_GIL_DISABLED
#error "The proof borrows references from mutable lists"
#endif

typedef struct {
    unsigned char reject[128];
    int integer_ok;
    int float_ok;
    int separator_ok;
    Py_ssize_t separator_size;
    int seen;
    int strings_only;
    int fill_forbidden;
    Py_ssize_t width;
    Py_ssize_t budget;
} Proof;

static int
alphabet_ok(Proof *proof, const char *alphabet)
{
    for (; *alphabet; alphabet++) {
        if (proof->reject[(unsigned char)*alphabet]) {
            return 0;
        }
    }
    return 1;
}

static int
text_ok(Proof *proof, PyObject *text)
{
    int kind = PyUnicode_KIND(text);
    const void *data = PyUnicode_DATA(text);
    Py_ssize_t n = PyUnicode_GET_LENGTH(text);
    for (Py_ssize_t i = 0; i < n; i++) {
        Py_UCS4 c = PyUnicode_READ(kind, data, i);
        if (c < 128 && proof->reject[c]) {
            return 0;
        }
    }
    return 1;
}

static int
sequence_ok(PyObject *seq)
{
    return PyList_CheckExact(seq) || PyTuple_CheckExact(seq);
}

static int
fields_ok(Proof *proof, PyObject *seq)
{
    if (!sequence_ok(seq)) {
        return 0;
    }
    Py_ssize_t n = PySequence_Fast_GET_SIZE(seq);
    for (Py_ssize_t i = 0; i < n; i++) {
        if (proof->seen && !proof->separator_ok) {
            return 0;
        }
        if (proof->seen) {
            if (proof->separator_size > proof->budget) {
                return 0;
            }
            proof->budget -= proof->separator_size;
        }
        proof->seen = 1;
        PyObject *v = PySequence_Fast_GET_ITEM(seq, i);
        Py_ssize_t cost = 32;  /* upper bound on supported scalars */
        if (proof->strings_only && !PyUnicode_CheckExact(v)) {
            return 0;
        }
        if (PyFloat_CheckExact(v)) {
            if (!proof->float_ok) {
                return 0;
            }
        }
        else if (PyLong_CheckExact(v)) {
            /* Avoid skipping decimal conversion errors for huge integers. */
            if (!proof->integer_ok) {
                return 0;
            }
            int overflow;
            (void)PyLong_AsLongAndOverflow(v, &overflow);
            if (overflow || PyErr_Occurred()) {
                return 0;
            }
        }
        else if (PyUnicode_CheckExact(v)) {
            cost = PyUnicode_GET_LENGTH(v);
            if (cost > proof->budget || !text_ok(proof, v)) {
                return 0;
            }
        }
        else if (v == Py_None || PyBool_Check(v)) {
            if (!alphabet_ok(proof, v == Py_None ? "None" :
                             (v == Py_True ? "True" : "False"))) {
                return 0;
            }
        }
        else {
            return 0;
        }
        /* For str(scalar), the upper bound is not an exact length.
           A forbidden fill therefore forces fallback at positive widths. */
        if (proof->fill_forbidden && proof->width > 0 &&
            (!PyUnicode_CheckExact(v) || cost < proof->width)) {
            return 0;
        }
        if (proof->width > cost) {
            cost = proof->width;
        }
        proof->budget -= cost;
        if (proof->budget < 0) {
            return 0;
        }
    }
    return 1;
}

static PyObject *
prove(PyObject *self, PyObject *args)
{
    PyObject *reject, *sep, *prefix, *rows;
    PyObject *fill = NULL;
    PyObject *width = NULL;
    PyObject *strings_only = NULL;
    if (!PyArg_ParseTuple(args, "OOOO|OOO:excludes", &reject, &sep, &prefix, &rows,
                          &width, &fill, &strings_only)) {
        return NULL;
    }
    if (!PyUnicode_CheckExact(reject) || !PyUnicode_IS_ASCII(reject) ||
        !PyUnicode_CheckExact(sep) || !sequence_ok(rows)) {
        Py_RETURN_FALSE;
    }
    Proof proof = {.budget = 1 << 24};
    for (Py_ssize_t i = 0; i < PyUnicode_GET_LENGTH(reject); i++) {
        proof.reject[PyUnicode_1BYTE_DATA(reject)[i]] = 1;
    }
    if (width != NULL) {
        if (fill == NULL || !PyUnicode_CheckExact(fill) ||
            PyUnicode_GET_LENGTH(fill) != 1 || !PyLong_CheckExact(width) ||
            (strings_only != NULL && !PyBool_Check(strings_only))) {
            Py_RETURN_FALSE;
        }
        proof.width = PyLong_AsSsize_t(width);
        if (proof.width < 0) {
            if (PyErr_ExceptionMatches(PyExc_OverflowError)) {
                PyErr_Clear();
            }
            return PyErr_Occurred() ? NULL : Py_NewRef(Py_False);
        }
        proof.fill_forbidden = !text_ok(&proof, fill);
        proof.strings_only = strings_only == Py_True;
    }
    proof.integer_ok = alphabet_ok(&proof, "-0123456789");
    proof.float_ok = alphabet_ok(&proof, "-+0123456789.einfa");
    proof.separator_size = PyUnicode_GET_LENGTH(sep);
    if (proof.separator_size > proof.budget) {
        Py_RETURN_FALSE;
    }
    proof.separator_ok = text_ok(&proof, sep);
    if (!fields_ok(&proof, prefix)) {
        return PyErr_Occurred() ? NULL : Py_NewRef(Py_False);
    }
    Py_ssize_t n = PySequence_Fast_GET_SIZE(rows);
    for (Py_ssize_t i = 0; i < n; i++) {
        if (!fields_ok(&proof, PySequence_Fast_GET_ITEM(rows, i))) {
            return PyErr_Occurred() ? NULL : Py_NewRef(Py_False);
        }
    }
    Py_RETURN_TRUE;
}

static PyMethodDef methods[] = {
    {"excludes", prove, METH_VARARGS,
     "excludes(forbidden_ascii, separator, prefix, rows[, width, fill, strings_only]) -> proved absent or unknown (False)"},
    {NULL, NULL, 0, NULL}
};

static struct PyModuleDef module = {
    PyModuleDef_HEAD_INIT, "_properties", NULL, -1, methods
};

PyMODINIT_FUNC
PyInit__properties(void)
{
    return PyModule_Create(&module);
}
