#include "numeric_bounds.h"

/* Per-binding history affects scheduling only. No row survives dispatch. */
typedef struct {
    unsigned int burst, left;
    int disabled, automatic, always, observe;
    unsigned int streak;
    unsigned long long native, rescued, early, missed;
} History;

#define HISTORY_NAME "_numeric_adaptive.history"

static void
release_history(PyObject *capsule)
{
    PyMem_Free(PyCapsule_GetPointer(capsule, HISTORY_NAME));
}

static PyObject *
evaluate(PyObject *self, History *history, PyObject *plan, PyObject *row,
         PyObject *spec, int tried);

static PyObject *
alternative(PyObject *self, PyObject *copy)
{
    PyObject *result = evaluate(self, NULL, PyTuple_GET_ITEM(self,1), copy,
                                PyTuple_GET_ITEM(self,5), 1);
    Py_DECREF(copy);
    return result;
}

static PyObject *
adaptive(PyObject *self, PyObject *row)
{
    History *h = PyCapsule_GetPointer(PyTuple_GET_ITEM(self,6), HISTORY_NAME);
    if (!h) return NULL;
    int tried = h->always || h->left != 0;
    if (tried) {
        if (!h->always) h->left--;
        PyObject *copy = snapshot(self,row);
        if (copy) {
            h->early++;
            return alternative(self,copy);
        }
        if (PyErr_Occurred()) return NULL;
        h->left = 0;
        h->streak = 0;
        h->missed++;
    }
    return evaluate(self,h->disabled ? NULL : h,PyTuple_GET_ITEM(self,0),row,PyTuple_GET_ITEM(self,4),tried);
}

#include "fused.h"

static PyMethodDef invoke = {"adaptive",adaptive,METH_O,NULL};

static PyObject *
stats(PyObject *module, PyObject *fn)
{
    if (!PyCFunction_Check(fn) || PyCFunction_GET_FUNCTION(fn)!=adaptive) {
        PyErr_SetString(PyExc_TypeError,"expected adaptive callable");
        return NULL;
    }
    PyObject *self = PyCFunction_GET_SELF(fn);
    History *h = PyCapsule_GetPointer(PyTuple_GET_ITEM(self,6), HISTORY_NAME);
    if (!h) return NULL;
    return Py_BuildValue("{sK,sK,sK,sK,sI}", "native",h->native,
                         h->observe ? "eligible" : "rescued",h->rescued,"early",h->early,
                         "missed",h->missed,"remaining",h->left);
}

static PyObject *
make(PyObject *module, PyObject *args)
{
    PyObject *a,*b,*keys,*bounds,*first,*second;
    int burst;
    if (!PyArg_ParseTuple(args,"OOOOOOi",&a,&b,&keys,&bounds,&first,&second,&burst))
        return NULL;
    if (burst< -6 || !PyTuple_CheckExact(keys) || !PyBytes_CheckExact(bounds) ||
        PyTuple_GET_SIZE(keys)>16 || PyBytes_GET_SIZE(bounds)!=25*PyTuple_GET_SIZE(keys))
        goto invalid;
    for (Py_ssize_t i=0;i<PyTuple_GET_SIZE(keys);i++) {
        if (!PyUnicode_CheckExact(PyTuple_GET_ITEM(keys,i))) goto invalid;
    }
    if (burst == -5 || burst == -6) {
#ifdef Py_GIL_DISABLED
        goto invalid;
#endif
        if (!valid_fused_spec(second,keys)) goto invalid;
        return burst == -5 ? bind_fused(args,keys) : PyCFunction_New(&fused_call,args);
    }
    History *h = PyMem_Calloc(1,sizeof(*h));
    if (!h) return PyErr_NoMemory();
    h->disabled = burst == -1;
    h->automatic = burst == -2;
    h->always = burst == -3;
    h->observe = burst == -4;
    h->burst = burst < 0 ? 0 : burst;
    PyObject *capsule = PyCapsule_New(h,HISTORY_NAME,release_history);
    if (!capsule) { PyMem_Free(h); return NULL; }
    PyObject *state = PyTuple_Pack(7,a,b,keys,bounds,first,second,capsule);
    Py_DECREF(capsule);
    if (!state) return NULL;
    PyObject *fn = PyCFunction_New(&invoke,state);
    Py_DECREF(state);
    return fn;
invalid:
    PyErr_SetString(PyExc_ValueError,"invalid adaptive guard");
    return NULL;
}
