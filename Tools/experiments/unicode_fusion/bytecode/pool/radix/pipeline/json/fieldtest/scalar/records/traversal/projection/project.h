/* Explicit binding of the multiformat row VM to dict input and JSON output.
 * Only exact builtins are traversed. No callbacks or tracked allocations
 * while borrowing dictionary entries. None requests the Python fallback. */
#include "weave.h"

static int
project_int(PyObject *v, int64_t *out)
{
    if (!PyLong_CheckExact(v)) return 0;
    PyLongObject *x = (PyLongObject *)v;
    if (_PyLong_IsCompact(x)) {
        *out = _PyLong_CompactValue(x);
        return 1;
    }
    if (_PyLong_NumBits(v) > 64) return 0;
    uint64_t mag = scalar_wide(x);
    if (_PyLong_IsNegative(x)) {
        if (mag > (UINT64_C(1)<<63)) return 0;
        *out = mag == (UINT64_C(1)<<63) ? INT64_MIN : -(int64_t)mag;
    }
    else {
        if (mag > INT64_MAX) return 0;
        *out = (int64_t)mag;
    }
    return 1;
}

/* Projection only observes the requested names. Rebind a displaced
 * operand independently. Instance insertion order is immaterial here. */
static inline PyObject *
project_load(PyDictObject *d, RecordSource src, PyObject *name, RecordOp *op)
{
    if (op->slot >= d->ma_keys->dk_nentries ||
        src.entries[op->slot].me_key != name) {
        Py_ssize_t slot = _PyDict_LookupIndex(d, name);
        if (slot < 0 || slot > UINT16_MAX) return NULL;
        op->slot = (uint16_t)slot;
    }
    if (src.split && op->slot >= src.split->capacity) return NULL;
    return record_load(src, *op);
}

static PyObject *
project_json(PyObject *module, PyObject *const *args, Py_ssize_t nargs)
{
    WeaveProgram program;
    if (nargs != 7 || !PyBytes_CheckExact(args[6]) ||
        !weave_compile(&program, (const uint8_t *)PyBytes_AS_STRING(args[6]),
                       PyBytes_GET_SIZE(args[6]))) {
        PyErr_SetString(PyExc_ValueError, "invalid projection program");
        return NULL;
    }
    for (int k = 1; k <= 5; k++) {
        if (!PyUnicode_CheckExact(args[k]) || (k >= 4 && !PyUnicode_IS_ASCII(args[k]))) {
            PyErr_SetString(PyExc_TypeError, "expected exact names and ASCII prefixes");
            return NULL;
        }
    }
    PyObject *rows = args[0];
    if (!PyList_CheckExact(rows) && !PyTuple_CheckExact(rows)) Py_RETURN_NONE;
    Py_ssize_t n = PySequence_Fast_GET_SIZE(rows);
    if (n > NP_LIMIT) Py_RETURN_NONE;
    if (!n) return PyUnicode_FromString("[]");
    PyObject **items = PySequence_Fast_ITEMS(rows);
    Nested p = {.total=2, .capacity=128, .maxchar=127,
                .w={.plan_first=1,.ascii_only=1}};
    p.ops = p.local;
    RecordOp loads[3] = {{0}, {1,0}, {2,0}};
    /* Keep each computed result once and only the projected slot needed
     * by the second walk. No borrowed pointer array or output dicts. */
    int64_t *results = PyMem_Malloc(n*(sizeof(int64_t)+sizeof(uint16_t)));
    if (!results) return PyErr_NoMemory();
    uint16_t *slots = (uint16_t *)(results+n);
    Py_ssize_t a = PyUnicode_GET_LENGTH(args[4]), b = PyUnicode_GET_LENGTH(args[5]);
    if (a > PY_SSIZE_T_MAX/4 || b > PY_SSIZE_T_MAX/4 ||
        n > (PY_SSIZE_T_MAX-p.total)/(a+b+3)) goto done;
    p.total += n*(a+b+3)-2;  /* closing braces and inter-row ", " */
    for (Py_ssize_t i = 0; i < n; i++) {
        if (!PyDict_CheckExact(items[i])) goto done;
        PyDictObject *d = (PyDictObject *)items[i];
        /* A general table may invoke user equality during lookup. */
        if (!DK_IS_UNICODE(d->ma_keys)) goto done;
        RecordSource src = record_source(items[i]);
        PyObject *id = project_load(d, src, args[1], &loads[0]);
        if (!id || !(PyUnicode_CheckExact(id) || PyBool_Check(id) ||
                     id == Py_None || (PyLong_CheckExact(id) && _PyLong_NumBits(id)<=64)))
            goto done;
        slots[i] = loads[0].slot;
        int64_t x[2];
        for (int j = 0; j < 2; j++) {
            PyObject *v = project_load(d, src, args[2+j], &loads[1+j]);
            if (!v || !project_int(v, &x[j])) goto done;
        }
        int64_t y = 0;
        if (!weave_row(&program, x[0], x[1], &y)) goto done;
        results[i] = y;
        uint64_t mag = y < 0 ? 0-(uint64_t)y : (uint64_t)y;
        if (!np_leaf(&p,id,0) || !np_add(&p,wide_digits(mag)+(y<0))) goto done;
    }
    p.out = PyUnicode_New(p.total, 127);
    if (!p.out) goto done;
    p.data = PyUnicode_DATA(p.out);
    p.kind = PyUnicode_1BYTE_KIND;
    np_char(&p,'[');
    for (Py_ssize_t i = 0; i < n; i++) {
        if (i) np_bytes(&p,", ",2);
        np_sep(&p,args[4]);
        RecordOp op = {.slot=slots[i]};
        np_emit_leaf(&p,record_load(record_source(items[i]),op),0);
        np_sep(&p,args[5]);
        int64_t y = results[i];
        uint64_t mag = y < 0 ? 0-(uint64_t)y : (uint64_t)y;
        if (y < 0) np_char(&p,'-');
        p.pos += wide_digits(mag);
        write_wide((Py_UCS1 *)p.data+p.pos,mag);
        np_char(&p,'}');
    }
    np_char(&p,']');
    assert(p.pos == p.total && p.index == p.count);
done:
    PyMem_Free(results);
    if (p.ops != p.local) PyMem_Free(p.ops);
    PyMem_Free(p.w.arena);
    if (p.out || PyErr_Occurred()) return p.out;
    Py_RETURN_NONE;
}
