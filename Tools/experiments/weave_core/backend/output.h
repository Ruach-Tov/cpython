/* The immutable tuple owns all constants for the duration of one call.
   Every instruction is one opcode byte and one unsigned operand byte. */
#define WEAVE_ENTITIES_ONLY
#include "../../unicode_fusion/runs.h"
#undef WEAVE_ENTITIES_ONLY
enum { LITERAL = 1, DECIMAL, CSV_TEXT, JSON_TEXT, CSV_SINGLE, HTML_TEXT, HTML_NO_QUOTES };
typedef struct {
    Py_ssize_t start, size;
    int doubled;
} Span;

typedef struct Output {
    JSONWriter writer;
    int render;  /* 1 for HTML str, 2 for HTML bytes */
    PyBytesWriter *bytes;
    PyObject *source, *strings, *keys;
    const unsigned char *code;
    Py_ssize_t size;
    int count, emitted;
    const char *raw;  /* CSV document or XML row buffer */
    Span spans[DEMAND_SLOTS];
} Output;

static void
discard_output(Output *o)
{
    if (o->bytes) PyBytesWriter_Discard(o->bytes);
    else json_writer_discard(&o->writer);
}

static int
output_utf8(Output *o, const char *data, Py_ssize_t length)
{
    if (o->bytes) return PyBytesWriter_WriteBytes(o->bytes, data, length);
    return PyUnicodeWriter_WriteUTF8(o->writer.tail, data, length);
}

static int
output_string(Output *o, PyObject *text)
{
    if (!o->bytes) return PyUnicodeWriter_WriteStr(o->writer.tail, text);
    Py_ssize_t length;
    const char *data = PyUnicode_AsUTF8AndSize(text, &length);
    return data ? output_utf8(o, data, length) : -1;
}

/* An ASCII delimiter cannot occur inside a UTF-8 continuation. The CSV
   scanner validates quote pairs. Consume each pair as one logical quote
   before escaping, and never rescan a replacement's ampersand. */
static int
html_span(Output *o, const char *s, Span span, int quotes)
{
    Py_ssize_t start = 0;
    for (Py_ssize_t i = 0; i < span.size; i++) {
        unsigned char ch = (unsigned char)s[i];
        if (ch >= 128 || !entities[ch]) continue;
        const char *replacement = entities[ch];
        if (!quotes && (ch == '"' || ch == 39)) {
            if (!span.doubled || ch != '"') continue;
            replacement = "\"";
        }
        if (i > start && output_utf8(o, s + start, i - start) < 0) return -1;
        if (output_utf8(o, replacement, strlen(replacement)) < 0) return -1;
        if (span.doubled && ch == '"') i++;
        start = i + 1;
    }
    return start == span.size ? 0 : output_utf8(o, s + start, span.size - start);
}

/* JSON positions are Unicode character offsets. Only unescaped ASCII
   strings can borrow byte spans directly. Decode other selected values
   after duplicate resolution and the predicate have settled. */
static int
html_field(Output *o, Span span, int quotes)
{
    if (o->raw) return html_span(o, o->raw + span.start, span, quotes);
    if (PyUnicode_IS_ASCII(o->source)) {
        const char *data = (const char *)PyUnicode_DATA(o->source) + span.start;
        if (!memchr(data, 92, span.size)) return html_span(o, data, span, quotes);
    }
    Py_ssize_t end;
    PyObject *text = scanstring_unicode(o->source, span.start, 1, &end);
    if (!text) return -1;
    const char *data = PyUnicode_AsUTF8AndSize(text, &span.size);
    int rc = data ? html_span(o, data, span, quotes) : -1;
    Py_DECREF(text);
    return rc;
}

static int
literal(Output *o, int i)
{
    return output_string(o, PyTuple_GET_ITEM(o->strings, i));
}

static int
open_output(Output *o, PyObject *spec, Program *p, PyObject *source)
{
    PyObject *code;
    if (PyTuple_CheckExact(spec) && PyTuple_GET_SIZE(spec) == 2) {
        PyObject *mode = PyTuple_GET_ITEM(spec, 0);
        if (!PyLong_CheckExact(mode)) goto invalid;
        long value = PyLong_AsLong(mode);
        if (value != 1 && value != 2) goto invalid;
        o->render = (int)value;
        spec = PyTuple_GET_ITEM(spec, 1);
    }
    if (!PyTuple_CheckExact(spec) || PyTuple_GET_SIZE(spec) != 3) goto invalid;
    o->strings = PyTuple_GET_ITEM(spec, 0);
    o->keys = PyTuple_GET_ITEM(spec, 1);
    code = PyTuple_GET_ITEM(spec, 2);
    if (!PyTuple_CheckExact(o->strings) || PyTuple_GET_SIZE(o->strings) < 3 ||
        !PyTuple_CheckExact(o->keys) || PyTuple_GET_SIZE(o->keys) > DEMAND_SLOTS ||
        !PyBytes_CheckExact(code)) goto invalid;
    for (Py_ssize_t i = 0; i < PyTuple_GET_SIZE(o->strings); i++)
        if (!PyUnicode_CheckExact(PyTuple_GET_ITEM(o->strings, i))) goto invalid;
    o->count = (int)PyTuple_GET_SIZE(o->keys);
    for (int i = 0; i < o->count; i++)
        if (!PyUnicode_CheckExact(PyTuple_GET_ITEM(o->keys, i))) goto invalid;
    o->code = (const unsigned char *)PyBytes_AS_STRING(code);
    o->size = PyBytes_GET_SIZE(code);
    if (!o->size || o->size % 2 || o->size > 512) goto invalid;
    for (Py_ssize_t i = 0; i < o->size; i += 2) {
        int op = o->code[i], arg = o->code[i+1];
        if (op == LITERAL ? arg >= PyTuple_GET_SIZE(o->strings) :
            op == DECIMAL ? arg >= p->outputs :
            o->render ? ((op != HTML_TEXT && op != HTML_NO_QUOTES) || arg >= o->count) :
            op >= CSV_TEXT && op <= CSV_SINGLE ? arg >= o->count : 1)
            goto invalid;
    }
    o->source = source;
    if (o->render == 2) {
        o->bytes = PyBytesWriter_Create(0);
        if (!o->bytes) return -1;
    }
    else {
        o->writer.ascii_only = 1;
        o->writer.tail = PyUnicodeWriter_Create(0);
        if (!o->writer.tail) return -1;
    }
    if (literal(o, 0) < 0) {
        discard_output(o);
        return -1;
    }
    return 0;
invalid:
    PyErr_SetString(PyExc_ValueError, "invalid output program");
    return -1;
}

static PyObject *
finish_output(Output *o)
{
    if (literal(o, 2) < 0) {
        discard_output(o);
        return NULL;
    }
    if (o->bytes) return PyBytesWriter_Finish(o->bytes);
    return json_writer_finish(&o->writer);
}

static void
reset_spans(Output *o)
{
    for (int i = 0; i < o->count; i++) o->spans[i].start = -1;
}

/* Excel dialect with QUOTE_MINIMAL and CRLF. Quotes double inside a cell. */
static int
csv_cell(PyUnicodeWriter *w, PyObject *s, int single)
{
    Py_ssize_t n = PyUnicode_GET_LENGTH(s);
    int kind = PyUnicode_KIND(s);
    const void *data = PyUnicode_DATA(s);
    int quote = single && !n;
    for (Py_ssize_t i = 0; !quote && i < n; i++) {
        Py_UCS4 c = PyUnicode_READ(kind, data, i);
        quote = c == ',' || c == '"' || c == '\r' || c == '\n';
    }
    if (!quote) return PyUnicodeWriter_WriteStr(w, s);
    if (PyUnicodeWriter_WriteChar(w, '"') < 0) return -1;
    Py_ssize_t start = 0;
    for (Py_ssize_t i = 0; i < n; i++) {
        if (PyUnicode_READ(kind, data, i) == '"') {
            if (PyUnicodeWriter_WriteSubstring(w, s, start, i+1) < 0 ||
                PyUnicodeWriter_WriteChar(w, '"') < 0) return -1;
            start = i+1;
        }
    }
    if (PyUnicodeWriter_WriteSubstring(w, s, start, n) < 0) return -1;
    return PyUnicodeWriter_WriteChar(w, '"');
}

static int
emit_text(Output *o, Span span, int op)
{
    if (o->render) return html_field(o, span, op == HTML_TEXT);
    PyUnicodeWriter *w = o->writer.tail;
    Py_ssize_t n = span.size;
    PyObject *s;
    if (o->raw) {
        const char *raw = o->raw + span.start;
        if (op != JSON_TEXT) {
            int quote = span.doubled || (op == CSV_SINGLE && !n) ||
                memchr(raw, ',', n) || memchr(raw, '\r', n) || memchr(raw, '\n', n);
            /* A bare quote in an unquoted cell needs doubling. */
            if (span.doubled || !memchr(raw, '"', n)) {
                if (quote && PyUnicodeWriter_WriteChar(w, '"') < 0) return -1;
                if (PyUnicodeWriter_WriteUTF8(w, raw, n) < 0) return -1;
                return quote ? PyUnicodeWriter_WriteChar(w, '"') : 0;
            }
        }
        s = PyUnicode_DecodeUTF8(raw, n, NULL);
        if (s && span.doubled) {
            PyObject *pair = PyUnicode_FromString("\"\"");
            PyObject *one = PyUnicode_FromString("\"");
            PyObject *clean = pair && one ? PyUnicode_Replace(s, pair, one, -1) : NULL;
            Py_XDECREF(pair);
            Py_XDECREF(one);
            Py_DECREF(s);
            s = clean;
        }
    }
    else {
        if (PyUnicode_IS_ASCII(o->source)) {
            const char *raw = (const char *)PyUnicode_DATA(o->source) + span.start;
            if (!memchr(raw, 92, n)) {
                if (op == JSON_TEXT && !memchr(raw, 127, n))
                    return PyUnicodeWriter_WriteASCII(w, raw-1, n+2);
                if (op != JSON_TEXT) {
                    int quote = (op == CSV_SINGLE && !n) || memchr(raw, ',', n);
                    return PyUnicodeWriter_WriteASCII(w, raw-quote, n+2*quote);
                }
            }
        }
        Py_ssize_t stop;
        s = scanstring_unicode(o->source, span.start, 1, &stop);
    }
    if (!s) return -1;
    int rc = op == JSON_TEXT ? write_escaped_ascii(&o->writer, s)
                             : csv_cell(w, s, op == CSV_SINGLE);
    Py_DECREF(s);
    return rc;
}

/* Return zero for replay, negative for errors and one for success. */
static int
emit_row(Output *o, Row *row)
{
    fresh_totals(row);
    int status = reduce_row(row);
    if (status <= 0) return status;
    if (!row->enabled) return 1;
    if (o->emitted && literal(o, 1) < 0) return -1;
    o->emitted = 1;
    for (Py_ssize_t i = 0; i < o->size; i += 2) {
        int op = o->code[i], arg = o->code[i+1];
        if (op == LITERAL) {
            if (literal(o, arg) < 0) return -1;
        }
        else if (op == DECIMAL) {
            if (!(row->enabled & BIT(arg))) return 0;
            if (row->wide[arg]) {
                if (o->bytes) {
                    PyObject *text = PyObject_Str(row->wide[arg]);
                    if (!text) return -1;
                    int rc = output_string(o, text);
                    Py_DECREF(text);
                    if (rc < 0) return -1;
                }
                else if (write_exact(o->writer.tail, row->wide[arg]) < 0) return -1;
                continue;
            }
            int64_t value = row->totals[arg];
            uint64_t m = value < 0 ? 0 - (uint64_t)value : (uint64_t)value;
            char digits[24], *end = digits + sizeof(digits), *p = end;
            do {
                *--p = '0' + m % 10;
                m /= 10;
            } while (m);
            if (value < 0) *--p = '-';
            if (output_utf8(o, p, end-p) < 0) return -1;
        }
        else {
            if (o->spans[arg].start < 0) return 0;
            if (emit_text(o, o->spans[arg], op) < 0) return -1;
        }
    }
    return 1;
}
