/* Only recognize short plain decimal integers here. Python int() handles
   whitespace, underscores, Unicode digits, digit limits and large operands. */
static int
matrix_integer(const char *s, Py_ssize_t n, int64_t *out)
{
    int negative = n && *s == '-';
    if (negative || (n && *s == '+')) { s++; n--; }
    if (!n || n > 19) return 0;
    uint64_t value = 0;
    for (Py_ssize_t i = 0; i < n; i++) {
        unsigned digit = (unsigned)(s[i] - '0');
        if (digit > 9) return 0;
        value = value * 10 + digit;
    }
    return signed_magnitude(value, negative, out);
}

/* Bind physical headers once per document. Sort demanded columns so
   unused cells need only a single column comparison. */
static PyObject *
csv_matrix(PyObject *self, PyObject *args)
{
    PyObject *text, *owner, *headers, *spec;
    Py_ssize_t limit;
    if (!PyArg_ParseTuple(args, "OUOnO", &owner, &text, &headers, &limit, &spec))
        return NULL;
    Program *p = PyCapsule_GetPointer(owner, PROGRAM);
    if (!p) return NULL;
    if (!PyTuple_CheckExact(headers) || PyTuple_GET_SIZE(headers) > DEMAND_SLOTS) {
        PyErr_SetString(PyExc_ValueError, "invalid header list");
        return NULL;
    }
    Row row OWN_ROW = {.p = p};
    int count = (int)PyTuple_GET_SIZE(headers);
    if (count != __builtin_popcount(p->states[0].needs) ||
        (count < 32 && p->states[0].needs != BIT(count)-1)) {
        PyErr_SetString(PyExc_ValueError, "expected dense slots");
        return NULL;
    }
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
    Matrix out = {0};
    if (open_matrix(&out, spec, p, text) < 0) return NULL;
    out.data = s;
    Py_ssize_t textcol[DEMAND_SLOTS], lens[DEMAND_SLOTS];
    const char *names[DEMAND_SLOTS];
    for (int k = 0; k < out.count; k++) {
        names[k] = PyUnicode_AsUTF8AndSize(PyTuple_GET_ITEM(out.keys, k), lens+k);
        if (!names[k]) goto error;
        textcol[k] = -1;
    }
    /* Dense leading columns have a direct column-to-slot mapping. */
    const uint32_t checks = p->checks;
    int dense = 0;
    int sequence[DEMAND_SLOTS];
    /* Local to this document. After 16 accepted rows stop saving spans
       until the next rejection. Always check the predicate at commit. */
    unsigned recent = 1;
    int header = 1;
    /* Offsets refer to the caller-owned, immutable UTF-8 document. */
    Py_ssize_t offsets[DEMAND_SLOTS], sizes[DEMAND_SLOTS];
    while (i < n) {
        if (s[i] == '\r' || s[i] == '\n') {
            if (header) goto replay;
            i++;
            continue;
        }
        reset_row(&row);
        reset_matrix(&out);
        int defer = p->withdraw && recent;
        uint32_t pending = 0;
        int next = 0, feature = 0;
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
                if (i == n) goto replay;
            }
            else {
                while (i < n && s[i] != ',' && s[i] != '\r' && s[i] != '\n') i++;
            }
            Py_ssize_t size = i - start;
            if (size > limit) goto replay;
            if (quoted) i++;
            if (header) {
                if (doubled) goto replay;
                for (int k = 0; k < out.count; k++)
                    if (size == lens[k] && !memcmp(s+start, names[k], size))
                        textcol[k] = col;
                for (int k = 0; k < count; k++) {
                    if (size == lengths[k] && !memcmp(s+start, keys[k], size))
                        column[k] = col;  /* DictReader keeps the last duplicate */
                }
            }
            else {
                while (feature < out.count && textcol[sequence[feature]] == col) {
                    int k = sequence[feature++];
                    out.spans[k] = (NumericSpan){start, size, doubled};
                }
                int slot = -1;
                if (dense && col < count) slot = order[col];
                else if (!dense && next < count && col == column[order[next]])
                    slot = order[next++];
                if (slot >= 0 && (!defer || (wanted(&row) & BIT(slot)))) {
                    if (checks & BIT(slot)) {
                        if (valid_cell(s+start, size)) mark_checked(&row, slot);
                    }
                    else if (defer && delay_slot(&row, slot)) {
                        offsets[slot] = start;
                        sizes[slot] = size;
                        pending |= BIT(slot);
                        COUNT(&row, deferred);
                    }
                    else {
                        int64_t v;
                        /* A failed conversion leaves the slot absent.
                           Only an accepted row needs to replay it. */
                        if (matrix_integer(s+start, size, &v)) put_integer(&row, slot, v);
                    }
                }
            }
            col++;
            if (i == n || s[i] == '\r' || s[i] == '\n') break;
            if (s[i++] != ',') goto replay;
        }
        if (header) {
            for (int k = 0; k < count; k++) {
                if (column[k] < 0) goto replay;
                int j = k;
                while (j && column[order[j-1]] > column[k]) {
                    order[j] = order[j-1];
                    j--;
                }
                order[j] = k;
            }
            /* Visit feature slots in physical order. Emit in logical order. */
            for (int k = 0; k < out.count; k++) {
                if (textcol[k] < 0) goto replay;
                int j = k;
                while (j && textcol[sequence[j-1]] > textcol[k]) {
                    sequence[j] = sequence[j-1];
                    j--;
                }
                sequence[j] = k;
            }
            dense = count > 0;
            for (int k = 0; k < count; k++)
                if (column[order[k]] != k) dense = 0;
            header = 0;
        }
        else {
            decide(&row);
            /* A row can reject one consumer while still supplying another.
               Adapt to unused operands, not just completely inactive rows. */
            uint32_t unused = p->states[0].needs & ~p->tests & ~row.required;
            recent = ((recent << 1) | !!unused) & 0xffff;
            pending &= row.required;
            if (pending) {
                while (pending) {
                    int k = __builtin_ctz(pending);
                    pending &= pending - 1;
                    int64_t v;
                    if (!matrix_integer(s+offsets[k], sizes[k], &v)) goto replay;
                    COUNT(&row, resumed);
                    put_integer(&row, k, v);
                }
            }
            int rc = emit_matrix(&out, &row);
            if (rc < 0) goto error;
            if (!rc) goto replay;
        }
    }
    return finish_matrix(&out);
replay:
    Py_DECREF(out.buffer);
    Py_RETURN_NOTIMPLEMENTED;
error:
    Py_DECREF(out.buffer);
    return NULL;
}
