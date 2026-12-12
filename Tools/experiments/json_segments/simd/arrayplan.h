// GIL-only compatibility experiment. The exact sequence keeps every item
// alive through both loops. No Python callbacks or tracked allocations here.
static inline int
plan_supported(PyObject *s)
{
    return PyUnicode_CheckExact(s) && PyUnicode_KIND(s) == PyUnicode_1BYTE_KIND;
}

static PyObject *
plan_array(PyObject *seq, PyObject *separator, int ascii)
{
    Py_ssize_t n = PySequence_Fast_GET_SIZE(seq);
    Py_ssize_t sep = PyUnicode_GET_LENGTH(separator);
    if (n < 2 || sep > (PY_SSIZE_T_MAX-2)/(n-1)) return NULL;
    PyObject **items = PySequence_Fast_ITEMS(seq);
    if (!plan_supported(items[0])) return NULL;
#if PREFLIGHT
    for (Py_ssize_t i=1; i<n; i++) {
        if (!plan_supported(items[i])) return NULL;
    }
#endif
    // 0 copies a clean string, 1 escapes without a saved mask, and
    // 2 + offset points into the bounded 16384-word arena.
    uint16_t local[128];
    uint16_t *ops = n <= 128 ? local : PyMem_Malloc((size_t)n * sizeof(*ops));
    if (!ops) return NULL;
    JSONWriter w = {.plan_first=1, .ascii_only=ascii};
    PyObject *out = NULL;
    Py_ssize_t total = 2 + (n-1)*sep;
    Py_ssize_t size = 0;
    Py_UCS4 maxchar = 127;
    for (Py_ssize_t i=0; i<n; i++) {
        PyObject *s = items[i];
#if !PREFLIGHT
        if (!plan_supported(s)) goto done;
#endif
        if (i && s == items[i-1]) {
            ops[i] = ops[i-1];
        }
        else {
            Py_ssize_t len = PyUnicode_GET_LENGTH(s);
            if (len > (PY_SSIZE_T_MAX-2)/6) goto done;
            if (!ascii && !PyUnicode_IS_ASCII(s)) maxchar = 255;
            size = vsize(&w, PyUnicode_1BYTE_DATA(s), len, ascii);
            ops[i] = size == len+2 ? 0 : !w.pending ? 1 : (uint16_t)(2+w.usedm);
            w.usedm += w.pending;
        }
        if (size > PY_SSIZE_T_MAX-total) goto done;
        total += size;
    }
    out = PyUnicode_New(total, maxchar);
    if (!out) goto done;
    Py_UCS1 *dst = PyUnicode_1BYTE_DATA(out);
    dst[0] = '[';
    Py_ssize_t pos = 1;
    for (Py_ssize_t i=0; i<n; i++) {
        if (i) {
            if (sep == 2) memcpy(dst+pos, PyUnicode_1BYTE_DATA(separator), 2);
            else memcpy(dst+pos, PyUnicode_1BYTE_DATA(separator), sep);
            pos += sep;
        }
        PyObject *s = items[i];
        if (!ops[i]) {
            Py_ssize_t len = PyUnicode_GET_LENGTH(s);
            dst[pos++] = '"';
            memcpy(dst+pos, PyUnicode_1BYTE_DATA(s), len);
            pos += len;
            dst[pos++] = '"';
        }
        else {
            const uint64_t *saved = ops[i] == 1 ? NULL : w.arena + (ops[i]-2);
            pos = json_emit_escape(out, pos, s, ascii, saved);
        }
    }
    assert(pos == total-1);
    dst[pos] = ']';
done:
    PyMem_Free(w.arena);
    if (ops != local) PyMem_Free(ops);
    return out;
}
