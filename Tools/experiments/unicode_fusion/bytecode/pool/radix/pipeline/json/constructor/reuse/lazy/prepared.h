/* A bound method holds the immutable template alive. Only try_plan can
 * receive the template. In particular, general encoding must never see
 * its dummy default function or borrow markers from another call. */
static inline int
matches(PyEncoderObject *plan, PyObject *const *a)
{
    return plan->markers == Py_None && plan->defaultfn == Py_None &&
        a[2] == plan->encoder && a[3] == plan->indent &&
        a[4] == plan->key_separator && a[5] == plan->item_separator &&
        a[6] == (plan->sort_keys ? Py_True : Py_False) &&
        a[7] == (plan->skipkeys ? Py_True : Py_False) &&
        a[8] == (plan->allow_nan ? Py_True : Py_False);
}

static PyObject *
fresh_run(PyObject *op, PyObject *obj, PyObject *const *a, int matched)
{
    /* Preserve Clinic validation including truth conversion order. */
    PyObject *fresh = PyObject_Vectorcall((PyObject *)Py_TYPE(op), a, 9, NULL);
    if (!fresh) return NULL;
    PyEncoderObject *local = PyEncoderObject_CAST(fresh);
    PyObject *out = matched ? NULL : try_plan(local, obj);
    if (!out && !PyErr_Occurred()) out = encode_general(local, obj, 0);
    Py_DECREF(fresh);
    return out;
}

static PyObject *
run_prepared(PyObject *op, PyObject *const *args, Py_ssize_t nargs)
{
    if (nargs != 10) {
        PyErr_SetString(PyExc_TypeError, "expected object and nine encoder arguments");
        return NULL;
    }
    PyEncoderObject *plan = PyEncoderObject_CAST(op);
    PyObject *obj = args[0];
    PyObject *const *a = args + 1;
    int matched = (a[0] == Py_None ||
        (PyDict_CheckExact(a[0]) && !PyDict_GET_SIZE(a[0]))) && matches(plan, a);
    if (matched) {
        PyObject *out = try_plan(plan, obj);
        if (out || PyErr_Occurred()) return out;
    }
    return fresh_run(op, obj, a, matched);
}

#include "lazy.h"

static PyMethodDef prepared_methods[] = {
    {"_arm", arm, METH_O, NULL},
    {"_run_lazy", _PyCFunction_CAST(run_lazy), METH_FASTCALL, NULL},
    {"_run_prepared", _PyCFunction_CAST(run_prepared), METH_FASTCALL, NULL},
    {NULL, NULL, 0, NULL}
};
