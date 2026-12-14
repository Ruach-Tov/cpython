#include "pycore_object.h"
#include "pycore_dict.h"

#ifdef Py_GIL_DISABLED
#error This experiment requires a GIL build
#endif

/* Only use a live embedded split table. A replacement __dict__, conversion
 * to combined storage, or an extra instance attribute invalidates the path. */
static PyDictObject *
settings(PyObject *owner)
{
    if (!(Py_TYPE(owner)->tp_flags & Py_TPFLAGS_INLINE_VALUES)) return NULL;
    PyDictObject *d = _PyObject_GetManagedDict(owner);
    if (!d || !PyDict_CheckExact(d) || d->ma_used != 6 ||
        d->ma_values != _PyObject_InlineValues(owner) ||
        !d->ma_values->valid || d->ma_values->capacity < 9 ||
        d->ma_keys->dk_kind != DICT_KEYS_SPLIT ||
        d->ma_keys->dk_nentries < 9) return NULL;
    return d;
}

/* Validate names once. Inline shared keys only grow. A class change
 * invalidates the version used to interpret these slots. */
static PyObject *
arm(PyObject *op, PyObject *owner)
{
    PyEncoderObject *plan = PyEncoderObject_CAST(op);
    PyTypeObject *tp = Py_TYPE(owner);
    if (plan->lazy_version || tp->tp_getattro != PyObject_GenericGetAttr ||
        plan->markers != Py_None || plan->defaultfn != Py_None ||
        plan->indent != Py_None || plan->fast_encode != write_escaped_ascii ||
        plan->sort_keys || plan->skipkeys || !plan->allow_nan ||
        !PyUnicode_CheckExact(plan->key_separator) ||
        !PyUnicode_CheckExact(plan->item_separator)) Py_RETURN_FALSE;
    PyObject *dict = PyObject_GenericGetDict(owner, NULL);
    if (!dict) return NULL;
    Py_DECREF(dict);
    if (tp != Py_TYPE(owner) || !PyUnstable_Type_AssignVersionTag(tp)) Py_RETURN_FALSE;
    unsigned int version = tp->tp_version_tag;
    const char *names[] = {"allow_nan","check_circular","default","ensure_ascii",
                           "indent","item_separator","key_separator","skipkeys","sort_keys"};
    PyDictObject *d = settings(owner);
    if (!d) Py_RETURN_FALSE;
    for (int i = 0; i < 9; i++) {
        PyObject *name = DK_UNICODE_ENTRIES(d->ma_keys)[i].me_key;
        if (!name || !PyUnicode_CheckExact(name) ||
            PyUnicode_CompareWithASCIIString(name, names[i])) Py_RETURN_FALSE;
        if (i == 2 || i == 5 || i == 6) continue;
        PyObject *attr = _PyType_LookupRef(tp, name);
        if (attr) {
            Py_DECREF(attr);
            Py_RETURN_FALSE;
        }
    }
    PyObject *fn = _PyType_LookupRef(tp, &_Py_ID(default));
    PyObject *key = _PyType_LookupRef(tp, &_Py_ID(key_separator));
    PyObject *item = _PyType_LookupRef(tp, &_Py_ID(item_separator));
    int ok = fn && PyFunction_Check(fn) && key == plan->key_separator &&
             item == plan->item_separator;
    Py_XDECREF(fn);
    Py_XDECREF(key);
    Py_XDECREF(item);
    if (!ok || !version || tp->tp_version_tag != version) Py_RETURN_FALSE;
    plan->lazy_version = version;
    Py_RETURN_TRUE;
}

static PyObject *
run_lazy(PyObject *op, PyObject *const *args, Py_ssize_t nargs)
{
    if (nargs != 3) {
        PyErr_SetString(PyExc_TypeError, "expected owner, object and escape function");
        return NULL;
    }
    PyEncoderObject *plan = PyEncoderObject_CAST(op);
    PyObject *owner = args[0], *obj = args[1];
    if (!plan->lazy_version || Py_TYPE(owner)->tp_version_tag != plan->lazy_version ||
        args[2] != plan->encoder) Py_RETURN_NONE;
    PyDictObject *d = settings(owner);
    if (!d) Py_RETURN_NONE;
    PyObject **v = d->ma_values->values;
    if (v[0] != Py_True || v[1] != Py_True || v[3] != Py_True ||
        v[4] != Py_None || v[7] != Py_False || v[8] != Py_False) Py_RETURN_NONE;
    PyObject *out = try_plan(plan, obj);
    if (out || PyErr_Occurred()) return out;
    /* No user code has run. Preserve the snapshot before allocating. */
    PyObject *fn = _PyType_LookupRef(Py_TYPE(owner), &_Py_ID(default));
    if (!fn || !PyFunction_Check(fn)) {
        Py_XDECREF(fn);
        Py_RETURN_NONE;
    }
    PyObject *markers = PyDict_New();
    PyObject *method = markers ? PyMethod_New(fn, owner) : NULL;
    Py_DECREF(fn);
    if (method) {
        PyObject *a[] = {markers, method, plan->encoder, Py_None,
                         plan->key_separator, plan->item_separator,
                         Py_False, Py_False, Py_True};
        out = fresh_run(op, obj, a, 1);
        Py_DECREF(method);
    }
    Py_XDECREF(markers);
    return out;
}
