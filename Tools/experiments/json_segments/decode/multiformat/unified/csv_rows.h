/* Only recognize short plain decimal integers here. Python int() handles
   whitespace, underscores, Unicode digits, digit limits and large operands. */
static int
decimal(const char *s, Py_ssize_t n, int64_t *out)
{
    int negative = n && *s == '-';
    if (negative || (n && *s == '+')) { s++; n--; }
    if (!n || n > 18) return 0;
    int64_t value = 0;
    for (Py_ssize_t i = 0; i < n; i++) {
        unsigned digit = (unsigned)(s[i] - '0');
        if (digit > 9) return 0;
        value = value * 10 + digit;
    }
    *out = negative ? -value : value;
    return 1;
}

/* Bind physical headers once per document. Sort demanded columns so
   unused cells need only a single column comparison. */
static PyObject *
csv_rows(PyObject *self, PyObject *args)
{
    PyObject *text, *owner, *headers;
    Py_ssize_t limit;
    if (!PyArg_ParseTuple(args, "OUOn", &owner, &text, &headers, &limit))
        return NULL;
    Program *p = PyCapsule_GetPointer(owner, PROGRAM);
    if (!p) return NULL;
    if (!PyTuple_CheckExact(headers) || PyTuple_GET_SIZE(headers) > DEMAND_SLOTS) {
        PyErr_SetString(PyExc_ValueError, "invalid header list");
        return NULL;
    }
    Row row = {.p = p};
    int count = (int)PyTuple_GET_SIZE(headers);
    Py_ssize_t lengths[DEMAND_SLOTS], column[DEMAND_SLOTS], i = 0, n;
    const char *keys[DEMAND_SLOTS];
    int order[DEMAND_SLOTS];
    for (int k = 0; k < count; k++) {
        PyObject *key = PyTuple_GET_ITEM(headers, k);
        if (!PyUnicode_CheckExact(key)) {
            PyErr_SetString(PyExc_TypeError, "expected str headers");
            return NULL;
        }
        keys[k] = PyUnicode_AsUTF8AndSize(key, lengths+k);
        if (!keys[k]) return NULL;
        column[k] = -1;
    }
    if (limit < 0) Py_RETURN_NOTIMPLEMENTED;
    const char *s = PyUnicode_AsUTF8AndSize(text, &n);
    if (!s) {
        if (!PyErr_ExceptionMatches(PyExc_UnicodeEncodeError)) return NULL;
        PyErr_Clear();
        Py_RETURN_NOTIMPLEMENTED;
    }
    /* Dense leading columns have a direct column-to-slot mapping. */
    int dense = 0;
    int header = 1;
    while (i < n) {
        if (s[i] == '\r' || s[i] == '\n') {
            if (header) Py_RETURN_NOTIMPLEMENTED;
            i++;
            continue;
        }
        row.seen = 0;
        int next = 0;
        Py_ssize_t col = 0;
        for (;;) {
            int quoted = i < n && s[i] == '"';
            if (quoted) i++;
            Py_ssize_t start = i;
            int doubled = 0;
            if (quoted) {
                while (i < n) {
                    if (s[i] != '"') i++;
                    else if (i + 1 < n && s[i+1] == '"') { doubled = 1; i += 2; }
                    else break;
                }
                if (i == n) Py_RETURN_NOTIMPLEMENTED;
            }
            else {
                while (i < n && s[i] != ',' && s[i] != '\r' && s[i] != '\n') i++;
            }
            Py_ssize_t size = i - start;
            if (size > limit) Py_RETURN_NOTIMPLEMENTED;
            if (quoted) i++;
            if (header) {
                if (doubled) Py_RETURN_NOTIMPLEMENTED;
                for (int k = 0; k < count; k++) {
                    if (size == lengths[k] && !memcmp(s+start, keys[k], size))
                        column[k] = col;  /* DictReader keeps the last duplicate */
                }
            }
            else if (dense) {
                if (col < count) {
                    int64_t v;
                    if (!decimal(s+start, size, &v)) Py_RETURN_NOTIMPLEMENTED;
                    put_integer(&row, order[col], v);
                }
            }
            else if (next < count && col == column[order[next]]) {
                int64_t v;
                if (!decimal(s+start, size, &v)) Py_RETURN_NOTIMPLEMENTED;
                do {
                    put_integer(&row, order[next++], v);
                } while (next < count && col == column[order[next]]);
            }
            col++;
            if (i == n || s[i] == '\r' || s[i] == '\n') break;
            if (s[i++] != ',') Py_RETURN_NOTIMPLEMENTED;
        }
        if (header) {
            for (int k = 0; k < count; k++) {
                if (column[k] < 0) Py_RETURN_NOTIMPLEMENTED;
                int j = k;
                while (j && column[order[j-1]] > column[k]) {
                    order[j] = order[j-1];
                    j--;
                }
                order[j] = k;
            }
            dense = count > 0;
            for (int k = 0; k < count; k++)
                if (column[order[k]] != k) dense = 0;
            header = 0;
        }
        else if (!reduce_row(&row)) Py_RETURN_NOTIMPLEMENTED;
    }
    return finish_row_sums(&row);
}
