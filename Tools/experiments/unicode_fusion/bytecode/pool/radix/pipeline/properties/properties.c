/* One-sided proof for a join of standard str() conversions. GIL build only. */
#include <Python.h>
#ifdef Py_GIL_DISABLED
#error "The proof borrows references from mutable lists"
#endif

#include "carry/plan.h"

typedef struct {
    Alphabet forbidden;
    unsigned char reject[128];
    unsigned char integer_ok, float_ok, none_ok, true_ok, false_ok;
} Policy;

typedef struct {
    Policy policy;
    int separator_ok;
    Py_ssize_t separator_size;
    int seen;
    int strings_only;
    int fill_forbidden;
    Py_ssize_t width;
    Py_ssize_t budget;
} Proof;

static int
text_ok(const Policy *policy, PyObject *text)
{
    int kind = PyUnicode_KIND(text);
    const void *data = PyUnicode_DATA(text);
    Py_ssize_t n = PyUnicode_GET_LENGTH(text);
    for (Py_ssize_t i = 0; i < n; i++) {
        Py_UCS4 c = PyUnicode_READ(kind, data, i);
        if (c < 128 && policy->reject[c]) {
            return 0;
        }
    }
    return 1;
}

static void
prepare(Policy *p, PyObject *reject)
{
    *p = (Policy){0};
    for (Py_ssize_t i = 0; i < PyUnicode_GET_LENGTH(reject); i++) {
        p->reject[PyUnicode_1BYTE_DATA(reject)[i]] = 1;
    }
    p->forbidden = text_chars(reject);
    p->integer_ok = disjoint(p->forbidden, scalar_chars[INTEGER]);
    p->float_ok = disjoint(p->forbidden, scalar_chars[FLOATING]);
    p->none_ok = disjoint(p->forbidden, scalar_chars[NONE_VALUE]);
    p->true_ok = disjoint(p->forbidden, scalar_chars[TRUE_VALUE]);
    p->false_ok = disjoint(p->forbidden, scalar_chars[FALSE_VALUE]);
}

/* An affirmative answer concerns the default str() alphabet only.
   Keep conversions which might raise on the ordinary execution path. */
static int
scalar_ok(const Policy *p, PyObject *v)
{
    if (PyUnicode_CheckExact(v)) {
        return text_ok(p, v);
    }
    if (PyFloat_CheckExact(v)) {
        return p->float_ok;
    }
    if (PyLong_CheckExact(v) && p->integer_ok) {
        int overflow;
        (void)PyLong_AsLongAndOverflow(v, &overflow);
        return !overflow && !PyErr_Occurred();
    }
    if (v == Py_None) {
        return p->none_ok;
    }
    if (PyBool_Check(v)) {
        return v == Py_True ? p->true_ok : p->false_ok;
    }
    return 0;
}

/* An exact translation dict may change between calls. Check every key
   without invoking user code. No meaning is assigned to its values. */
static int
covers(const Policy *p, PyObject *table)
{
    if (!PyDict_CheckExact(table) || PyDict_GET_SIZE(table) > 128) {
        return 0;
    }
    Py_ssize_t pos = 0;
    PyObject *key;
    while (PyDict_Next(table, &pos, &key, NULL)) {
        if (!PyLong_CheckExact(key)) {
            return 0;
        }
        int overflow;
        long c = PyLong_AsLongAndOverflow(key, &overflow);
        if (overflow || c < 0 || c >= 128 || !p->reject[c]) {
            return 0;
        }
    }
    return 1;
}

static PyObject *
check(PyObject *self, PyObject *const *args, Py_ssize_t n)
{
    Policy p;
    memcpy(&p, PyBytes_AS_STRING(self), sizeof(p));
    if (n != 1 && n != 2) {
        PyErr_SetString(PyExc_TypeError, "expected value and optional translation table");
        return NULL;
    }
    if (IS_PLAN(args[0])) {
        int safe = disjoint(p.forbidden, ((Plan *)args[0])->possible);
        return PyBool_FromLong(safe && (n == 1 || covers(&p, args[1])));
    }
    int ok = (n == 1 || (PyUnicode_CheckExact(args[0]) && covers(&p, args[1])))
             && scalar_ok(&p, args[0]);
    return PyErr_Occurred() ? NULL : PyBool_FromLong(ok);
}

static PyMethodDef checker = {
    "accepts", _PyCFunction_CAST(check), METH_FASTCALL, NULL
};

static PyObject *
compile_policy(PyObject *self, PyObject *reject)
{
    if (!PyUnicode_CheckExact(reject) || !PyUnicode_IS_ASCII(reject)) {
        PyErr_SetString(PyExc_ValueError, "expected exact ASCII rejection set");
        return NULL;
    }
    Policy p;
    prepare(&p, reject);
    PyObject *data = PyBytes_FromStringAndSize((const char *)&p, sizeof(p));
    if (!data) {
        return NULL;
    }
    PyObject *result = PyCFunction_New(&checker, data);
    Py_DECREF(data);
    return result;
}

static int
is_policy(PyObject *obj)
{
    return PyCFunction_Check(obj) &&
           PyCFunction_GET_FUNCTION(obj) == checker.ml_meth;
}

/* Bound unary consumer for sites calling text.translate(default_table).
   Check the text first so dirty inputs skip dictionary validation. */
static PyObject *
translate(PyObject *ctx, PyObject *text)
{
    PyObject *table = PyTuple_GET_ITEM(ctx, 1);
    if (!PyUnicode_CheckExact(text) && !IS_PLAN(text)) {
        return PyObject_CallMethod(text, "translate", "(O)", table);
    }
    Policy p;
    PyObject *fn = PyTuple_GET_ITEM(ctx, 0);
    memcpy(&p, PyBytes_AS_STRING(PyCFunction_GET_SELF(fn)), sizeof(p));
    if (IS_PLAN(text)) {
        PyObject *s = render_plan(text);
        if (s == NULL) {
            return NULL;
        }
        if (disjoint(p.forbidden, ((Plan *)text)->possible) && covers(&p, table)) {
            return s;
        }
        PyObject *result = PyUnicode_Translate(s, table, "ignore");
        Py_DECREF(s);
        return result;
    }
    if (text_ok(&p, text) && covers(&p, table)) {
        return Py_NewRef(text);
    }
    return PyUnicode_Translate(text, table, "ignore");
}

static PyMethodDef translation = {
    "translate", translate, METH_O, NULL
};

static PyObject *
translator(PyObject *self, PyObject *args)
{
    PyObject *fn, *table;
    if (!PyArg_ParseTuple(args, "OO:translator", &fn, &table)) {
        return NULL;
    }
    if (!is_policy(fn)) {
        PyErr_SetString(PyExc_TypeError, "expected a compiled policy");
        return NULL;
    }
    return PyCFunction_New(&translation, args);
}

static int
sequence_ok(PyObject *seq)
{
    return PyList_CheckExact(seq) || PyTuple_CheckExact(seq);
}

static int
fields_ok(Proof *proof, PyObject *seq)
{
    if (!sequence_ok(seq)) {
        return 0;
    }
    Py_ssize_t n = PySequence_Fast_GET_SIZE(seq);
    for (Py_ssize_t i = 0; i < n; i++) {
        if (proof->seen && !proof->separator_ok) {
            return 0;
        }
        if (proof->seen) {
            if (proof->separator_size > proof->budget) {
                return 0;
            }
            proof->budget -= proof->separator_size;
        }
        proof->seen = 1;
        PyObject *v = PySequence_Fast_GET_ITEM(seq, i);
        Py_ssize_t cost = 32;  /* upper bound on supported scalars */
        if (proof->strings_only && !PyUnicode_CheckExact(v)) {
            return 0;
        }
        if (PyUnicode_CheckExact(v)) {
            cost = PyUnicode_GET_LENGTH(v);
        }
        if (cost > proof->budget || !scalar_ok(&proof->policy, v)) {
            return 0;
        }
        /* For str(scalar), the upper bound is not an exact length.
           A forbidden fill therefore forces fallback at positive widths. */
        if (proof->fill_forbidden && proof->width > 0 &&
            (!PyUnicode_CheckExact(v) || cost < proof->width)) {
            return 0;
        }
        if (proof->width > cost) {
            cost = proof->width;
        }
        proof->budget -= cost;
        if (proof->budget < 0) {
            return 0;
        }
    }
    return 1;
}

static PyObject *
prove(PyObject *self, PyObject *args)
{
    PyObject *reject, *sep, *prefix, *rows;
    PyObject *fill = NULL;
    PyObject *width = NULL;
    PyObject *strings_only = NULL;
    if (!PyArg_ParseTuple(args, "OOOO|OOO:excludes", &reject, &sep, &prefix, &rows,
                          &width, &fill, &strings_only)) {
        return NULL;
    }
    if (!PyUnicode_CheckExact(sep) || !sequence_ok(rows)) {
        Py_RETURN_FALSE;
    }
    Proof proof = {.budget = 1 << 24};
    if (PyUnicode_CheckExact(reject) && PyUnicode_IS_ASCII(reject)) {
        prepare(&proof.policy, reject);
    }
    else if (is_policy(reject)) {
        memcpy(&proof.policy, PyBytes_AS_STRING(PyCFunction_GET_SELF(reject)),
               sizeof(Policy));
    }
    else {
        Py_RETURN_FALSE;
    }
    if (width != NULL) {
        if (fill == NULL || !PyUnicode_CheckExact(fill) ||
            PyUnicode_GET_LENGTH(fill) != 1 || !PyLong_CheckExact(width) ||
            (strings_only != NULL && !PyBool_Check(strings_only))) {
            Py_RETURN_FALSE;
        }
        proof.width = PyLong_AsSsize_t(width);
        if (proof.width < 0) {
            if (PyErr_ExceptionMatches(PyExc_OverflowError)) {
                PyErr_Clear();
            }
            return PyErr_Occurred() ? NULL : Py_NewRef(Py_False);
        }
        proof.fill_forbidden = !text_ok(&proof.policy, fill);
        proof.strings_only = strings_only == Py_True;
    }
    proof.separator_size = PyUnicode_GET_LENGTH(sep);
    if (proof.separator_size > proof.budget) {
        Py_RETURN_FALSE;
    }
    proof.separator_ok = text_ok(&proof.policy, sep);
    if (!fields_ok(&proof, prefix)) {
        return PyErr_Occurred() ? NULL : Py_NewRef(Py_False);
    }
    Py_ssize_t n = PySequence_Fast_GET_SIZE(rows);
    for (Py_ssize_t i = 0; i < n; i++) {
        if (!fields_ok(&proof, PySequence_Fast_GET_ITEM(rows, i))) {
            return PyErr_Occurred() ? NULL : Py_NewRef(Py_False);
        }
    }
    Py_RETURN_TRUE;
}

#include "carry/copy/fuse.h"
#include "carry/copy/mask/pack.h"

static PyMethodDef methods[] = {
    {"pack", pack, METH_VARARGS, "Compile up to eight ASCII policies into one join classifier."},
    {"fused", _PyCFunction_CAST(fused), METH_FASTCALL, "Copy and collect ASCII membership."},
    {"one_policy", _PyCFunction_CAST(one_policy), METH_FASTCALL, "Return (clean, output) for one compiled policy."},
    {"adaptive", _PyCFunction_CAST(adaptive), METH_FASTCALL, "Choose fusion or join then scan for one policy."},
    {"separate", _PyCFunction_CAST(separate), METH_FASTCALL, "Join then collect ASCII membership."},
    {"portable", _PyCFunction_CAST(portable), METH_FASTCALL, "Scalar fused control."},
    {"scan", _PyCFunction_CAST(fast_scan), METH_FASTCALL, "Test an exact string against one policy."},
    {"defer", _PyCFunction_CAST(defer_join), METH_FASTCALL, "Plan a join or decline with None."},
    {"eager", _PyCFunction_CAST(eager), METH_FASTCALL, "Eager control for deferred join."},
    {"translator", translator, METH_VARARGS, "Bind a policy and live table to unary translation."},
    {"policy", compile_policy, METH_O, "Compile an ASCII rejection set."},
    {"excludes", prove, METH_VARARGS,
     "excludes(forbidden_ascii, separator, prefix, rows[, width, fill, strings_only]) -> proved absent or unknown (False)"},
    {NULL, NULL, 0, NULL}
};

static struct PyModuleDef module = {
    PyModuleDef_HEAD_INIT, "_properties", NULL, -1, methods
};

PyMODINIT_FUNC
PyInit__properties(void)
{
#ifdef VECTOR_COPY
    have_shifts = __builtin_cpu_supports("avx512f");
    have_lookup = __builtin_cpu_supports("avx512vbmi") && __builtin_cpu_supports("avx512bw");
#endif
    return init_plans() < 0 ? NULL : PyModule_Create(&module);
}
