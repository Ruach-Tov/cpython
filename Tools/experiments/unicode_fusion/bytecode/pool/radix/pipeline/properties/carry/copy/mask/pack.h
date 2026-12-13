/* Compare strategies with the same conversion, call and result conventions. */
enum Strategy { COPY_MASK, SCAN_MASK, REPEAT_SCAN, ALPHABET_MASK, AUTO_MASK, PROBE_MASK, RETIRE_MASK, DISPATCH_MASK };

static PyObject *
run_pack(PyObject *ctx, PyObject *const *args, Py_ssize_t n)
{
    if (!valid_inputs(args, n)) {
        return NULL;
    }
    PyObject *parts = string_parts(args[1]);
    if (!parts) {
        return NULL;
    }
    PyObject *policies = PyTuple_GET_ITEM(ctx, 0);
    const unsigned char *table = (const unsigned char *)PyBytes_AS_STRING(PyTuple_GET_ITEM(ctx, 1));
    int mode = (int)PyLong_AsLong(PyTuple_GET_ITEM(ctx, 2));
    Py_ssize_t count = PyTuple_GET_SIZE(policies);
    Checks checks = {table, 0, (1u << count) - 1, 0};
    Alphabet a = {0};
    if (mode >= AUTO_MASK) {
        checks.retire = mode - AUTO_MASK;
        mode = prefer_copy(args[0], parts) ? COPY_MASK : SCAN_MASK;
    }
    PyObject *result;
    if (mode == COPY_MASK || mode == ALPHABET_MASK) {
        result = copy_join(args[0], parts, &a, 1, NULL, NULL,
                           mode == COPY_MASK ? &checks : NULL);
    }
    else {
        result = PyUnicode_Join(args[0], parts);
    }
    Py_DECREF(parts);
    if (!result) {
        return NULL;
    }
    if (mode == SCAN_MASK) {
        lookup_part(&checks, result, NULL, 0);
    }
    else if (mode == REPEAT_SCAN || mode == ALPHABET_MASK) {
        for (Py_ssize_t i = 0; i < count; i++) {
            Policy p;
            PyObject *fn = PyTuple_GET_ITEM(policies, i);
            memcpy(&p, PyBytes_AS_STRING(PyCFunction_GET_SELF(fn)), sizeof(p));
            int clean = mode == REPEAT_SCAN ? clean_text(result, &p) :
                                                disjoint(a, p.forbidden);
            if (!clean) {
                checks.hits |= 1u << i;
            }
        }
    }
    return Py_BuildValue("(IN)", checks.hits, result);
}

static PyMethodDef packed_fn = {
    "classify", _PyCFunction_CAST(run_pack), METH_FASTCALL, NULL
};

static PyObject *
pack(PyObject *self, PyObject *args)
{
    PyObject *policies;
    const char *strategy = "auto";
    if (!PyArg_ParseTuple(args, "O|s:pack", &policies, &strategy)) {
        return NULL;
    }
    if (!PyTuple_CheckExact(policies) || PyTuple_GET_SIZE(policies) < 1 ||
        PyTuple_GET_SIZE(policies) > 8) {
        PyErr_SetString(PyExc_ValueError, "expected tuple of one to eight policies");
        return NULL;
    }
    static const char *const modes[] = {"copy", "scan", "repeat", "alphabet", "auto", "probe", "retire", "dispatch"};
    int mode = 0;
    while (mode <= DISPATCH_MASK && strcmp(strategy, modes[mode]) != 0) {
        mode++;
    }
    if (mode > DISPATCH_MASK) {
        PyErr_SetString(PyExc_ValueError, "unknown policy strategy");
        return NULL;
    }
    unsigned char table[HEADER_BYTES + 256 * ENTRY_BYTES];
    memset(table, 0, HEADER_BYTES);
    for (Py_ssize_t i = 0; i < PyTuple_GET_SIZE(policies); i++) {
        PyObject *fn = PyTuple_GET_ITEM(policies, i);
        if (!is_policy(fn)) {
            PyErr_SetString(PyExc_TypeError, "expected compiled policy");
            return NULL;
        }
        Policy p;
        memcpy(&p, PyBytes_AS_STRING(PyCFunction_GET_SELF(fn)), sizeof(p));
        int single = -1;
        for (int c = 0; c < 128; c++) {
            if (p.reject[c]) {
                table[c] |= 1u << i;
                single = single == -1 ? c : 255;
            }
        }
        table[128+i] = single < 0 ? 255 : single;
    }
    Py_ssize_t size = HEADER_BYTES;
    if (mode == DISPATCH_MASK) {
        unsigned states = 1u << PyTuple_GET_SIZE(policies);
        memset(table + HEADER_BYTES, 0, states * ENTRY_BYTES);
        compile_states(table, states - 1);
        size += states * ENTRY_BYTES;
    }
    PyObject *ctx = Py_BuildValue("(Oy#i)", policies, (const char *)table,
                                  size, mode);
    if (!ctx) {
        return NULL;
    }
    PyObject *fn = PyCFunction_New(&packed_fn, ctx);
    Py_DECREF(ctx);
    return fn;
}

/* Diagnostic only. State number is the remaining bit mask. */
static PyObject *
describe_states(PyObject *self, PyObject *fn)
{
    if (!PyCFunction_Check(fn) ||
        PyCFunction_GET_FUNCTION(fn) != packed_fn.ml_meth) {
        PyErr_SetString(PyExc_TypeError, "expected a packed classifier");
        return NULL;
    }
    PyObject *ctx = PyCFunction_GET_SELF(fn);
    if (PyLong_AsLong(PyTuple_GET_ITEM(ctx, 2)) != DISPATCH_MASK) {
        PyErr_SetString(PyExc_ValueError, "expected dispatch mode");
        return NULL;
    }
    const unsigned char *table = (const unsigned char *)PyBytes_AS_STRING(PyTuple_GET_ITEM(ctx, 1));
    static const char *const names[] = {"unreachable", "done", "byte", "pair", "range", "packed"};
    Py_ssize_t n = 1 << PyTuple_GET_SIZE(PyTuple_GET_ITEM(ctx, 0));
    PyObject *result = PyTuple_New(n);
    if (!result) {
        return NULL;
    }
    for (Py_ssize_t i = 0; i < n; i++) {
        const unsigned char *e = entry_for(table, (unsigned)i);
        PyObject *desc = Py_BuildValue("(sii)", names[e[0]], e[1], e[2]);
        if (!desc) {
            Py_DECREF(result);
            return NULL;
        }
        PyTuple_SET_ITEM(result, i, desc);
    }
    return result;
}
