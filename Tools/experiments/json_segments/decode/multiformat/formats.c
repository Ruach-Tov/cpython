#define PY_SSIZE_T_CLEAN
#include <Python.h>
#include "binding.h"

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

static int
names(PyObject *a, PyObject *b)
{
    if (PyUnicode_CheckExact(a) && PyUnicode_CheckExact(b)) return 1;
    PyErr_SetString(PyExc_TypeError, "two exact str names required");
    return 0;
}

/* Excel dialect, newline='', UTF-8 spans. Rewindable input allows
   conservative restart on unsupported syntax or computation. */
static PyObject *
csv_sum(PyObject *self, PyObject *args)
{
    PyObject *text, *a, *b, *wire;
    Py_ssize_t limit;
    WeaveProgram p;
    if (!PyArg_ParseTuple(args, "UOOOn", &text, &a, &b, &wire, &limit) ||
        !names(a,b) || !bind_program(&p, wire)) return NULL;
    if (limit < 0) Py_RETURN_NOTIMPLEMENTED;
    /* ASCII delimiters never occur within a UTF-8 multibyte character.
       Byte length conservatively bounds the field's character count. */
    Py_ssize_t n, i = 0, lengths[2];
    const char *s = PyUnicode_AsUTF8AndSize(text, &n);
    const char *keys[2];
    if (!s || !(keys[0] = PyUnicode_AsUTF8AndSize(a, lengths)) ||
        !(keys[1] = PyUnicode_AsUTF8AndSize(b, lengths+1))) {
        if (!PyErr_ExceptionMatches(PyExc_UnicodeEncodeError)) return NULL;
        PyErr_Clear();
        Py_RETURN_NOTIMPLEMENTED;
    }
    Py_ssize_t column[2] = {-1,-1};
    int header = 1;
    int64_t total = 0;
    while (i < n) {
        if (s[i] == '\r' || s[i] == '\n') {
            if (header) Py_RETURN_NOTIMPLEMENTED;
            i++;
            continue;
        }
        int64_t values[2] = {0,0};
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
                for (int k = 0; k < 2; k++) {
                    if (size == lengths[k] && !memcmp(s+start, keys[k], size))
                        column[k] = col;  /* DictReader keeps the last duplicate */
                }
            }
            else if (col == column[0] || col == column[1]) {
                int64_t v;
                if (!decimal(s+start, size, &v)) Py_RETURN_NOTIMPLEMENTED;
                if (col == column[0]) values[0] = v;
                if (col == column[1]) values[1] = v;
            }
            col++;
            if (i == n || s[i] == '\r' || s[i] == '\n') break;
            if (s[i++] != ',') Py_RETURN_NOTIMPLEMENTED;
        }
        if (column[0] < 0 || column[1] < 0 ||
            col <= column[0] || col <= column[1]) Py_RETURN_NOTIMPLEMENTED;
        if (header) header = 0;
        else if (!weave_row(&p, values[0], values[1], &total)) Py_RETURN_NOTIMPLEMENTED;
    }
    return PyLong_FromInt64(total);
}

/* ElementTree supplies expanded names and decoded attributes/text. A target
   retains just the current row. Only direct root children can be records. */
typedef struct {
    PyObject_HEAD
    WeaveProgram program;
    PyObject *record, *key[2];
    Py_ssize_t depth;
    int children, active, seen, pending, failed;
    char buf[20];
    Py_ssize_t used;
    int64_t value[2], total;
} Target;

static void
dispose(Target *t)
{
    Py_DECREF(t->record);
    Py_DECREF(t->key[0]);
    Py_DECREF(t->key[1]);
    Py_TYPE(t)->tp_free((PyObject *)t);
}

static PyObject *
start(Target *t, PyObject *args)
{
    PyObject *tag, *attrs;
    if (!PyArg_ParseTuple(args, "UO!", &tag, &PyDict_Type, &attrs)) return NULL;
    t->depth++;
    if (t->failed) Py_RETURN_NONE;
    if (t->depth == 2) {
        t->active = PyUnicode_Equal(tag, t->record);
        t->seen = 0;
        if (t->active && !t->children) {
            for (int k = 0; k < 2; k++) {
                PyObject *v = PyDict_GetItemWithError(attrs, t->key[k]);
                if (!v && PyErr_Occurred()) return NULL;
                if (!v || !PyUnicode_CheckExact(v) || !PyUnicode_IS_ASCII(v) ||
                    !decimal((const char *)PyUnicode_1BYTE_DATA(v),
                             PyUnicode_GET_LENGTH(v), &t->value[k])) {
                    t->failed = 1;
                    break;
                }
                t->seen |= 1 << k;
            }
        }
    }
    else if (t->active && t->children && t->depth == 3) {
        t->used = 0;
        for (int k = 0; k < 2; k++) {
            if (!(t->seen & (1 << k)) && PyUnicode_Equal(tag, t->key[k]))
                t->pending |= 1 << k;
        }
    }
    else if (t->pending) t->failed = 1;  /* mixed content */
    Py_RETURN_NONE;
}

static PyObject *
data(Target *t, PyObject *text)
{
    if (t->pending && !t->failed) {
        if (!PyUnicode_CheckExact(text) || !PyUnicode_IS_ASCII(text) ||
            PyUnicode_GET_LENGTH(text) > (Py_ssize_t)sizeof(t->buf) - t->used) {
            t->failed = 1;
        }
        else {
            Py_ssize_t n = PyUnicode_GET_LENGTH(text);
            memcpy(t->buf+t->used, PyUnicode_1BYTE_DATA(text), n);
            t->used += n;
        }
    }
    Py_RETURN_NONE;
}

static PyObject *
end(Target *t, PyObject *tag)
{
    if (!t->depth) {
        PyErr_SetString(PyExc_ValueError, "unbalanced XML events");
        return NULL;
    }
    if (t->depth == 3 && t->pending && !t->failed) {
        int64_t v;
        if (!decimal(t->buf, t->used, &v)) t->failed = 1;
        else {
            if (t->pending & 1) t->value[0] = v;
            if (t->pending & 2) t->value[1] = v;
            t->seen |= t->pending;
        }
        t->pending = 0;
    }
    if (t->depth == 2 && t->active && !t->failed) {
        if (t->seen != 3 || !weave_row(&t->program, t->value[0], t->value[1], &t->total))
            t->failed = 1;
        t->active = 0;
    }
    t->depth--;
    Py_RETURN_NONE;
}

static PyObject *
finish(Target *t, PyObject *ignored)
{
    if (t->failed || t->depth) Py_RETURN_NOTIMPLEMENTED;
    return PyLong_FromInt64(t->total);
}

static PyMethodDef target_methods[] = {
    {"start", (PyCFunction)start, METH_VARARGS, NULL},
    {"end", (PyCFunction)end, METH_O, NULL},
    {"data", (PyCFunction)data, METH_O, NULL},
    {"close", (PyCFunction)finish, METH_NOARGS, NULL},
    {NULL}
};

static PyTypeObject TargetType = {
    PyVarObject_HEAD_INIT(NULL, 0)
    .tp_name = "_weave_formats.Target",
    .tp_basicsize = sizeof(Target),
    .tp_flags = Py_TPFLAGS_DEFAULT,
    .tp_dealloc = (destructor)dispose,
    .tp_methods = target_methods,
};

static PyObject *
target(PyObject *self, PyObject *args)
{
    PyObject *a, *b, *record, *wire;
    int children;
    WeaveProgram program = {0};
    if (!PyArg_ParseTuple(args, "OOOOp", &record, &a, &b, &wire, &children) ||
        !names(a,b) || !names(record,record) || !bind_program(&program,wire)) return NULL;
    Target *t = (Target *)TargetType.tp_alloc(&TargetType, 0);
    if (!t) return NULL;
    t->key[0] = Py_NewRef(a);
    t->key[1] = Py_NewRef(b);
    t->record = Py_NewRef(record);
    t->program = program;
    t->children = children;
    return (PyObject *)t;
}

static PyObject *
validate(PyObject *self, PyObject *wire)
{
    WeaveProgram program;
    if (!bind_program(&program, wire)) return NULL;
    Py_RETURN_NONE;
}

static PyMethodDef methods[] = {
    {"validate", validate, METH_O, NULL},
    {"csv_sum", csv_sum, METH_VARARGS, NULL},
    {"xml_target", target, METH_VARARGS, NULL},
    {NULL}
};
static struct PyModuleDef module = {
    PyModuleDef_HEAD_INIT, "_weave_formats", NULL, -1, methods
};
PyMODINIT_FUNC
PyInit__weave_formats(void)
{
    if (PyType_Ready(&TargetType) < 0) return NULL;
    return PyModule_Create(&module);
}
