/* Two-state inclusive output scan. Exact Python integers throughout.
   In a balanced subtree the right child starts at left(parent_state).
   Only the left summary is needed during descent. */
#define PY_SSIZE_T_CLEAN
#include <Python.h>

typedef struct { PyObject *r[2][3]; } Map;
typedef struct {
    PyObject *row[3][4], *zero, *one, *samples, *out;
    Map *tree;
} Scan;

static void
clear_map(Map *m)
{
    for (int i = 0; i < 2; i++) {
        for (int j = 0; j < 3; j++) {
            Py_CLEAR(m->r[i][j]);
        }
    }
}

/* c + a*x + b*y. Zero and one are cached exact ints. */
static PyObject *
apply(Scan *s, PyObject *c, PyObject *a, PyObject *x, PyObject *b, PyObject *y)
{
    PyObject *v = Py_NewRef(c);
    for (int i = 0; i < 2; i++) {
        PyObject *k = i ? b : a, *w = i ? y : x;
        if (k == s->zero || w == s->zero) {
            continue;
        }
        PyObject *p = k == s->one ? Py_NewRef(w) : PyNumber_Multiply(k, w);
        if (!p) {
            Py_DECREF(v);
            return NULL;
        }
        if (v == s->zero) {
            Py_SETREF(v, p);
        }
        else {
            Py_SETREF(v, PyNumber_Add(v, p));
            Py_DECREF(p);
            if (!v) {
                return NULL;
            }
        }
    }
    return v;
}

static PyObject *
offset(Scan *s, int i, Py_ssize_t pos)
{
    PyObject **r = s->row[i];
    if (!s->samples || r[2] == s->zero) {
        return Py_NewRef(r[3]);
    }
    return apply(s, r[3], r[2], PyTuple_GET_ITEM(s->samples, pos), s->zero, s->zero);
}

static int
build(Scan *s, Py_ssize_t lo, Py_ssize_t hi, Map *dest)
{
    if (hi-lo == 1) {
        for (int i = 0; i < 2; i++) {
            dest->r[i][0] = Py_NewRef(s->row[i][0]);
            dest->r[i][1] = Py_NewRef(s->row[i][1]);
            if (!(dest->r[i][2] = offset(s, i, lo))) {
                return -1;
            }
        }
        return 0;
    }
    Py_ssize_t mid = lo + (hi-lo)/2;
    Map *left = &s->tree[mid], right = {0};
    int status = -1;
    if (build(s, lo, mid, left) < 0 || build(s, mid, hi, &right) < 0) {
        goto done;
    }
    for (int i = 0; i < 2; i++) {
        PyObject **r = right.r[i];
        for (int j = 0; j < 3; j++) {
            dest->r[i][j] = apply(s, j == 2 ? r[2] : s->zero,
                                  r[0], left->r[0][j], r[1], left->r[1][j]);
            if (!dest->r[i][j]) {
                goto done;
            }
        }
    }
    status = 0;
done:
    clear_map(&right);
    return status;
}

static PyObject *
evaluate(Scan *s, int i, Py_ssize_t pos, PyObject *x, PyObject *y)
{
    PyObject *c = offset(s, i, pos);
    if (!c) {
        return NULL;
    }
    PyObject *v = apply(s, c, s->row[i][0], x, s->row[i][1], y);
    Py_DECREF(c);
    return v;
}

static int
emit(Scan *s, Py_ssize_t lo, Py_ssize_t hi, PyObject *x, PyObject *y)
{
    if (hi-lo == 1) {
        PyObject *v = evaluate(s, 2, lo, x, y);
        if (!v) {
            return -1;
        }
        PyList_SET_ITEM(s->out, lo, v);
        return 0;
    }
    Py_ssize_t mid = lo + (hi-lo)/2;
    if (emit(s, lo, mid, x, y) < 0) {
        return -1;
    }
    Map *m = &s->tree[mid];
    PyObject **r = m->r[0], **t = m->r[1];
    PyObject *a = apply(s, r[2], r[0], x, r[1], y);
    if (!a) {
        return -1;
    }
    PyObject *b = apply(s, t[2], t[0], x, t[1], y);
    int status = b ? emit(s, mid, hi, a, b) : -1;
    Py_DECREF(a);
    Py_XDECREF(b);
    return status;
}

static int
serial(Scan *s, Py_ssize_t n, PyObject *x, PyObject *y)
{
    Py_INCREF(x);
    Py_INCREF(y);
    int status = -1;
    for (Py_ssize_t i = 0; i < n; i++) {
        if (emit(s, i, i+1, x, y) < 0) {
            goto done;
        }
        PyObject *a = evaluate(s, 0, i, x, y);
        if (!a) {
            goto done;
        }
        PyObject *b = evaluate(s, 1, i, x, y);
        if (!b) {
            Py_DECREF(a);
            goto done;
        }
        Py_SETREF(x, a);
        Py_SETREF(y, b);
    }
    status = 0;
done:
    Py_DECREF(x);
    Py_DECREF(y);
    return status;
}

static int
ints(PyObject *v, Py_ssize_t n)
{
    if (!PyTuple_CheckExact(v) || PyTuple_GET_SIZE(v) != n) {
        return 0;
    }
    for (Py_ssize_t i = 0; i < n; i++) {
        if (!PyLong_CheckExact(PyTuple_GET_ITEM(v, i))) {
            return 0;
        }
    }
    return 1;
}

static PyObject *
scan(PyObject *self, PyObject *args)
{
    PyObject *rows, *start, *data;
    int tree;
    Scan s = {0};
    if (!PyArg_ParseTuple(args, "OOOp", &rows, &start, &data, &tree)) {
        return NULL;
    }
    if (!ints(start, 2) || !PyTuple_CheckExact(rows) || PyTuple_GET_SIZE(rows) != 3) {
        goto invalid;
    }
    for (int i = 0; i < 3; i++) {
        PyObject *row = PyTuple_GET_ITEM(rows, i);
        if (!ints(row, 4)) {
            goto invalid;
        }
        for (int j = 0; j < 4; j++) {
            s.row[i][j] = PyTuple_GET_ITEM(row, j);
        }
    }
    Py_ssize_t n;
    if (PyLong_CheckExact(data)) {
        n = PyLong_AsSsize_t(data);
        if (PyErr_Occurred()) {
            return NULL;
        }
        for (int i = 0; i < 3; i++) {
            if (PyObject_IsTrue(s.row[i][2])) {
                goto invalid;
            }
        }
    }
    else if (PyTuple_CheckExact(data) && ints(data, PyTuple_GET_SIZE(data))) {
        n = PyTuple_GET_SIZE(data);
        s.samples = data;
    }
    else {
        goto invalid;
    }
    if (n <= 0) {
        return PyList_New(0);
    }
    PyObject *x = PyTuple_GET_ITEM(start, 0), *y = PyTuple_GET_ITEM(start, 1);
    s.zero = PyLong_FromLong(0);
    s.one = PyLong_FromLong(1);
    int status = -1;
    if (!s.zero || !s.one || !(s.out = PyList_New(n))) {
        goto done;
    }
    if (tree) {
        s.tree = PyMem_Calloc(n, sizeof(Map));
        if (!s.tree) {
            PyErr_NoMemory();
            goto done;
        }
        if (build(&s, 0, n, s.tree) == 0) {
            status = emit(&s, 0, n, x, y);
        }
        for (Py_ssize_t i = 0; i < n; i++) {
            clear_map(&s.tree[i]);
        }
        PyMem_Free(s.tree);
    }
    else {
        status = serial(&s, n, x, y);
    }
done:
    Py_XDECREF(s.zero);
    Py_XDECREF(s.one);
    if (status < 0) {
        Py_CLEAR(s.out);
    }
    return s.out;
invalid:
    PyErr_SetString(PyExc_TypeError, "expected two-state integer plan and count or tuple");
    return NULL;
}

static PyMethodDef methods[] = {
    {"scan", scan, METH_VARARGS, NULL},
    {NULL, NULL, 0, NULL}
};
static struct PyModuleDef module = {
    PyModuleDef_HEAD_INIT, "_prefix", NULL, -1, methods
};
PyMODINIT_FUNC
PyInit__prefix(void)
{
    return PyModule_Create(&module);
}
