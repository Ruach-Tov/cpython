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

static const char *entities[128] = {
    ['&'] = "&amp;", ['<'] = "&lt;", ['>'] = "&gt;",
    ['"'] = "&quot;", [39] = "&#x27;"
};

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

static PyObject *
realize(PyObject *snapshot, Run *runs, int html, int bytes)
{
    Size size = {html ? sizeof("<table></table>")-1 : 0, 127, 0};
    Py_ssize_t count = PyTuple_GET_SIZE(snapshot);
    Run scratch;
    for (Py_ssize_t i = 0; i < count; i++) {
        PyObject *item = PyTuple_GET_ITEM(snapshot, i);
        Run *r = html ? &runs[i] : &scratch;
        if (html) {
            if (!PyTuple_CheckExact(item) || PyTuple_GET_SIZE(item) != 2 ||
                !PyLong_CheckExact(PyTuple_GET_ITEM(item, 0)) ||
                !decimal(r, PyTuple_GET_ITEM(item, 0))) {
                Py_RETURN_NONE;
            }
            if (reserve(&size, sizeof("<tr><td></td><td></td></tr>")-1 + r->digits) < 0) {
                return NULL;
            }
            item = PyTuple_GET_ITEM(item, 1);
        }
        if (!PyUnicode_CheckExact(item)) {
            Py_RETURN_NONE;
        }
        r->text = item;
        r->start = html ? 0 : 1;
        Py_ssize_t length = PyUnicode_GET_LENGTH(item);
        r->length = html ? length : Py_MAX(0, length-2);
        if (measure(&size, r, html, bytes) < 0) {
            return NULL;
        }
    }
    if (size.surrogate) {
        /* Preserve the complete exception object, including character offsets. */
        Py_RETURN_NONE;
    }
    PyObject *result = bytes ? PyBytes_FromStringAndSize(NULL, size.size)
                             : PyUnicode_New(size.size, size.maximum);
    if (!result) {
        return NULL;
    }
    Output out = {bytes ? (void *)PyBytes_AS_STRING(result) : PyUnicode_DATA(result),
                  bytes ? 1 : PyUnicode_KIND(result), bytes, 0};
    if (html) {
        PUT(&out, "<table>");
    }
    for (Py_ssize_t i = 0; i < count; i++) {
        Run *r = html ? &runs[i] : &scratch;
        if (html) {
            PUT(&out, "<tr><td>");
            literal(&out, r->number + sizeof(r->number)-r->digits, r->digits);
            PUT(&out, "</td><td>");
        }
        else {
            /* Fixed slices can regenerate their range from the snapshot. */
            r->text = PyTuple_GET_ITEM(snapshot, i);
            r->start = 1;
            r->length = Py_MAX(0, PyUnicode_GET_LENGTH(r->text)-2);
            r->escape = 0;
        }
        if (!bytes && !r->escape && r->length && PyUnicode_KIND(r->text) != out.kind) {
            if (PyUnicode_CopyCharacters(result, out.at, r->text, r->start, r->length) < 0) {
                Py_DECREF(result);
                return NULL;
            }
            out.at += r->length;
        }
        else if (r->length) {
            emit(&out, r, r->escape);
        }
        if (html) {
            PUT(&out, "</td></tr>");
        }
    }
    if (html) {
        PUT(&out, "</table>");
    }
    assert(out.at == size.size);
    return result;
}

/* Prove the fixed stride before allocating. A sample may select this
   experiment, but never determines output size or validity. */
static PyObject *
four_byte_slices(PyObject *snapshot)
{
    Py_ssize_t count = PyTuple_GET_SIZE(snapshot);
    Py_ssize_t length = 0;
    for (Py_ssize_t i = 0; i < count; i++) {
        PyObject *s = PyTuple_GET_ITEM(snapshot, i);
        if (!PyUnicode_CheckExact(s) || PyUnicode_KIND(s) != 4 ||
            PyUnicode_GET_LENGTH(s) < 3) {
            Py_RETURN_NONE;
        }
        Py_ssize_t n = PyUnicode_GET_LENGTH(s)-2;
        if (n > PY_SSIZE_T_MAX/4 - length) {
            PyErr_SetString(PyExc_OverflowError, "UTF-8 output too large");
            return NULL;
        }
        const Py_UCS4 *src = PyUnicode_4BYTE_DATA(s)+1;
        unsigned other = 0;
        for (Py_ssize_t j = 0; j < n; j++) {
            other |= src[j] < 65536;
        }
        if (other) {
            Py_RETURN_NONE;
        }
        length += n;
    }
    PyObject *result = PyBytes_FromStringAndSize(NULL, 4*length);
    if (!result) {
        return NULL;
    }
    unsigned char *dst = (unsigned char *)PyBytes_AS_STRING(result);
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
    return result;
}

static PyObject *
assemble(PyObject *module, PyObject *args)
{
    int html, bytes, adaptive = 1;
    PyObject *source;
    if (!PyArg_ParseTuple(args, "Opp|p", &source, &html, &bytes, &adaptive)) {
        return NULL;
    }
    if (!PyList_CheckExact(source) && !PyTuple_CheckExact(source)) {
        Py_RETURN_NONE;
    }
    PyObject *snapshot = PyTuple_CheckExact(source) ? Py_NewRef(source) : PyList_AsTuple(source);
    if (!snapshot) {
        return NULL;
    }
    Py_ssize_t count = PyTuple_GET_SIZE(snapshot);
    /* Dense four-byte fields favor the interpreter's UTF-8 encoder.
       Sample at most 16 evenly spaced rows. This affects only strategy. */
    int flat = 0;
    if (bytes && adaptive && !html && count) {
        Py_ssize_t samples = Py_MIN(count, 16);
        int wide = 0;
        for (Py_ssize_t i = 0; i < samples; i++) {
            PyObject *s = PyTuple_GET_ITEM(snapshot, (count / samples) * i);
            if (PyUnicode_CheckExact(s) && PyUnicode_GET_LENGTH(s) >= 66 &&
                PyUnicode_KIND(s) == 4 && PyUnicode_READ_CHAR(s, 1) >= 65536 &&
                PyUnicode_READ_CHAR(s, PyUnicode_GET_LENGTH(s)/2) >= 65536) {
                wide++;
            }
        }
        flat = wide * 2 > samples;
    }
    if (flat) {
        PyObject *fixed = four_byte_slices(snapshot);
        if (fixed != Py_None) {
            Py_DECREF(snapshot);
            return fixed;
        }
        Py_DECREF(fixed);
    }
    Run local[16];
    Run *runs = !html || count <= 16 ? local : PyMem_Calloc(count, sizeof(Run));
    PyObject *result = runs ? realize(snapshot, runs, html, bytes && !flat) : PyErr_NoMemory();
    if (flat && result && result != Py_None) {
        PyObject *encoded = PyUnicode_AsUTF8String(result);
        Py_DECREF(result);
        result = encoded;
    }
    if (runs && runs != local) {
        PyMem_Free(runs);
    }
    Py_DECREF(snapshot);
    return result;
}

static int
scalar(PyObject *obj)
{
    return PyUnicode_CheckExact(obj) || PyLong_CheckExact(obj) ||
           PyFloat_CheckExact(obj) || PyBool_Check(obj) || obj == Py_None;
}

static PyObject *
singleton(PyObject *module, PyObject *obj)
{
    PyObject *k, *v;
    Py_ssize_t pos = 0;
    if (!PyDict_CheckExact(obj) || PyDict_GET_SIZE(obj) != 1 ||
        !PyDict_Next(obj, &pos, &k, &v) || !scalar(k) || !scalar(v)) {
        Py_RETURN_NONE;
    }
    Py_INCREF(k);
    Py_INCREF(v);
    PyObject *text = PyUnicode_FromFormat("{%R: %R}", k, v);
    Py_DECREF(v);
    Py_DECREF(k);
    if (!text) {
        return NULL;
    }
    return Py_BuildValue("NOO", text, Py_True, Py_False);
}

static PyMethodDef methods[] = {
    {"assemble", assemble, METH_VARARGS, NULL},
    {"singleton", singleton, METH_O, NULL},
    {NULL, NULL, 0, NULL}
};
static struct PyModuleDef def = {PyModuleDef_HEAD_INIT, "_assembly", NULL, -1, methods};
PyMODINIT_FUNC PyInit__assembly(void) { return PyModule_Create(&def); }
