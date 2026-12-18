/* ASCII substitutions shared by Unicode assembly and UTF-8 CSV spans. */
static const char *entities[128] = {
    ['&'] = "&amp;", ['<'] = "&lt;", ['>'] = "&gt;",
    ['"'] = "&quot;", [39] = "&#x27;"
};

#ifndef WEAVE_ENTITIES_ONLY
/* Synchronous private assembly. An immutable snapshot owns all source strings.
   Only finished Unicode or bytes objects escape to the caller. */
#include <Python.h>

typedef struct {
    PyObject *text;
    Py_ssize_t start, length;
    char number[3 * sizeof(long) + 2];
    int digits;
    int escape;
} Run;

typedef struct {
    Py_ssize_t size;
    Py_UCS4 maximum;
    int surrogate;
} Size;

static int
reserve(Size *size, Py_ssize_t n)
{
    if (n > PY_SSIZE_T_MAX - size->size) {
        PyErr_SetString(PyExc_OverflowError, "output too large");
        return -1;
    }
    size->size += n;
    return 0;
}

static int
measure(Size *size, Run *run, int html, int bytes)
{
    if (reserve(size, run->length) < 0) {
        return -1;
    }
    PyObject *s = run->text;
    run->escape = html;
    if (html && PyUnicode_IS_ASCII(s) && run->length >= 64) {
        const char *data = PyUnicode_DATA(s);
        Py_ssize_t n = run->length;
        if (!memchr(data, '&', n) && !memchr(data, '<', n) &&
            !memchr(data, '>', n) && !memchr(data, '"', n) && !memchr(data, 39, n)) {
            run->escape = 0;
            return 0;
        }
    }
    if (!html && (PyUnicode_IS_ASCII(s) ||
                  (!bytes && PyUnicode_MAX_CHAR_VALUE(s) <= size->maximum))) {
        return 0;
    }
    int kind = PyUnicode_KIND(s);
    void *data = PyUnicode_DATA(s);
    for (Py_ssize_t j = run->start; j < run->start + run->length; j++) {
        Py_UCS4 ch = PyUnicode_READ(kind, data, j);
        if (ch < 128) {
            if (html && entities[ch] && reserve(size, strlen(entities[ch])-1) < 0) {
                return -1;
            }
        }
        else {
            size->maximum = Py_MAX(size->maximum, ch);
            if (!bytes && !html &&
                (ch >= 65536 || (kind == 2 && ch > 255) || kind == 1)) {
                /* Already need the source width. */
                break;
            }
            if (bytes) {
                size->surrogate |= Py_UNICODE_IS_SURROGATE(ch);
                if (reserve(size, ch < 2048 ? 1 : ch < 65536 ? 2 : 3) < 0) {
                    return -1;
                }
            }
        }
    }
    return 0;
}

typedef struct {
    void *data;
    int kind;
    int bytes;
    Py_ssize_t at;
} Output;

static void
literal(Output *out, const char *s, Py_ssize_t n)
{
    if (out->kind == 1) {
        memcpy((char *)out->data + out->at, s, n);
        out->at += n;
    }
    else {
        for (Py_ssize_t j = 0; j < n; j++) {
            PyUnicode_WRITE(out->kind, out->data, out->at++, s[j]);
        }
    }
}
#define PUT(out, s) literal(out, s, sizeof(s)-1)

static void
emit(Output *out, Run *run, int html)
{
    PyObject *s = run->text;
    int kind = PyUnicode_KIND(s);
    void *data = PyUnicode_DATA(s);
    if (!html && kind == out->kind && (!out->bytes || PyUnicode_IS_ASCII(s))) {
        memcpy((char *)out->data + (size_t)out->at * kind,
               (char *)data + (size_t)run->start * kind, (size_t)run->length * kind);
        out->at += run->length;
        return;
    }
    for (Py_ssize_t j = run->start; j < run->start + run->length; j++) {
        Py_UCS4 ch = PyUnicode_READ(kind, data, j);
        if (html && ch < 128 && entities[ch]) {
            literal(out, entities[ch], strlen(entities[ch]));
        }
        else if (!out->bytes || ch < 128) {
            PyUnicode_WRITE(out->kind, out->data, out->at++, ch);
        }
        else {
            unsigned char *p = out->data;
            if (ch < 2048) {
                p[out->at++] = 0xc0 | (ch >> 6);
            }
            else {
                if (ch < 65536) {
                    p[out->at++] = 0xe0 | (ch >> 12);
                }
                else {
                    p[out->at++] = 0xf0 | (ch >> 18);
                    p[out->at++] = 0x80 | ((ch >> 12) & 63);
                }
                p[out->at++] = 0x80 | ((ch >> 6) & 63);
            }
            p[out->at++] = 0x80 | (ch & 63);
        }
    }
}

static int
decimal(Run *run, PyObject *index)
{
    int overflow;
    long value = PyLong_AsLongAndOverflow(index, &overflow);
    if (overflow) {
        return 0;
    }
    unsigned long n = value < 0 ? 0UL - (unsigned long)value : (unsigned long)value;
    char *end = run->number + sizeof(run->number);
    char *p = end;
    do {
        *--p = '0' + n % 10;
        n /= 10;
    } while (n);
    if (value < 0) {
        *--p = '-';
    }
    run->digits = (int)(end-p);
    return 1;
}


/* 1 prepared, 0 unsupported, -1 error. The caller owns the snapshot. */
static int
plan_rows(PyObject *snapshot, Run *runs, int html, int bytes, Size *size)
{
    Py_ssize_t count = PyTuple_GET_SIZE(snapshot);
    Run scratch;
    if (html && reserve(size, sizeof("<table></table>")-1) < 0) {
        return -1;
    }
    for (Py_ssize_t i = 0; i < count; i++) {
        PyObject *item = PyTuple_GET_ITEM(snapshot, i);
        Run *r = html ? &runs[i] : &scratch;
        if (html) {
            if (!PyTuple_CheckExact(item) || PyTuple_GET_SIZE(item) != 2 ||
                !PyLong_CheckExact(PyTuple_GET_ITEM(item, 0)) ||
                !decimal(r, PyTuple_GET_ITEM(item, 0))) {
                return 0;
            }
            if (reserve(size, sizeof("<tr><td></td><td></td></tr>")-1 + r->digits) < 0) {
                return -1;
            }
            item = PyTuple_GET_ITEM(item, 1);
        }
        if (!PyUnicode_CheckExact(item)) {
            return 0;
        }
        r->text = item;
        r->start = html ? 0 : 1;
        Py_ssize_t length = PyUnicode_GET_LENGTH(item);
        r->length = html ? length : Py_MAX(0, length-2);
        if (measure(size, r, html, bytes) < 0) {
            return -1;
        }
    }
    return 1;
}

static int
write_rows(PyObject *snapshot, Run *runs, int html, PyObject *result, Output *out)
{
    Py_ssize_t count = PyTuple_GET_SIZE(snapshot);
    int bytes = out->bytes;
    Run scratch;
    if (html) {
        PUT(out, "<table>");
    }
    for (Py_ssize_t i = 0; i < count; i++) {
        Run *r = html ? &runs[i] : &scratch;
        if (html) {
            PUT(out, "<tr><td>");
            literal(out, r->number + sizeof(r->number)-r->digits, r->digits);
            PUT(out, "</td><td>");
        }
        else {
            /* Fixed slices can regenerate their range from the snapshot. */
            r->text = PyTuple_GET_ITEM(snapshot, i);
            r->start = 1;
            r->length = Py_MAX(0, PyUnicode_GET_LENGTH(r->text)-2);
            r->escape = 0;
        }
        if (!bytes && !r->escape && r->length && PyUnicode_KIND(r->text) != out->kind) {
            if (PyUnicode_CopyCharacters(result, out->at, r->text, r->start, r->length) < 0) {
                return -1;
            }
            out->at += r->length;
        }
        else if (r->length) {
            emit(out, r, r->escape);
        }
        if (html) {
            PUT(out, "</td></tr>");
        }
    }
    if (html) {
        PUT(out, "</table>");
    }
    return 0;
}

static int
fixed_size(PyObject *snapshot, Size *size)
{
    Py_ssize_t count = PyTuple_GET_SIZE(snapshot);
    Py_ssize_t length = 0;
    for (Py_ssize_t i = 0; i < count; i++) {
        PyObject *s = PyTuple_GET_ITEM(snapshot, i);
        if (!PyUnicode_CheckExact(s) || PyUnicode_KIND(s) != 4 ||
            PyUnicode_GET_LENGTH(s) < 3) {
            return 0;
        }
        Py_ssize_t n = PyUnicode_GET_LENGTH(s)-2;
        if (n > PY_SSIZE_T_MAX/4 - length) {
            PyErr_SetString(PyExc_OverflowError, "UTF-8 output too large");
            return -1;
        }
        const Py_UCS4 *src = PyUnicode_4BYTE_DATA(s)+1;
        unsigned other = 0;
        for (Py_ssize_t j = 0; j < n; j++) {
            other |= src[j] < 65536;
        }
        if (other) {
            return 0;
        }
        length += n;
    }
    return reserve(size, 4*length) < 0 ? -1 : 1;
}

static void
fixed_write(PyObject *snapshot, unsigned char *dst)
{
    Py_ssize_t count = PyTuple_GET_SIZE(snapshot);
    for (Py_ssize_t i = 0; i < count; i++) {
        PyObject *s = PyTuple_GET_ITEM(snapshot, i);
        const Py_UCS4 *src = PyUnicode_4BYTE_DATA(s)+1;
        Py_ssize_t n = PyUnicode_GET_LENGTH(s)-2;
        for (Py_ssize_t j = 0; j < n; j++) {
            Py_UCS4 c = src[j];
            dst[4*j] = 0xf0 | (c >> 18);
            dst[4*j+1] = 0x80 | ((c >> 12) & 63);
            dst[4*j+2] = 0x80 | ((c >> 6) & 63);
            dst[4*j+3] = 0x80 | (c & 63);
        }
        dst += 4*n;
    }
}
#endif  /* WEAVE_ENTITIES_ONLY */
