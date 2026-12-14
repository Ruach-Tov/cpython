#define PY_SSIZE_T_CLEAN
#include <Python.h>
#include "weave.h"
#include "text_sink.h"
#include "event_sink.h"

#include "machine.h"

static void
release(PyObject *capsule)
{
    Program *p = PyCapsule_GetPointer(capsule, PROGRAM);
    Py_DECREF(p->owner);
    PyMem_Free(p);
}

static int
set_name(State *s, PyObject *name)
{
    if (!PyUnicode_CheckExact(name)) return 0;
    s->key = name;
    s->name = PyUnicode_AsUTF8AndSize(name, &s->size);
    return s->name && s->size > 0;
}

static int
validate(Program *p, PyObject *edges, PyObject *code)
{
    State *root = p->states;
    root->slot = -1;
    uint32_t slots = 0, used = 0;
    for (int i = 1; i < p->count; i++) {
        PyObject *edge = PyTuple_GET_ITEM(edges, i-1);
        if (!PyTuple_CheckExact(edge) || PyTuple_GET_SIZE(edge) != 3) return 0;
        /* Keep the capsule owner graph limited to exact immutable values. */
        if (!PyLong_CheckExact(PyTuple_GET_ITEM(edge, 0)) ||
            !PyLong_CheckExact(PyTuple_GET_ITEM(edge, 2))) return 0;
        State *s = root + i;
        PyObject *name;
        if (!PyArg_ParseTuple(edge, "iOi", &s->parent, &name, &s->slot) ||
            s->parent < 0 || s->parent >= i ||
            s->slot < -1 || s->slot >= DEMAND_SLOTS ||
            !set_name(s, name)) return 0;
        State *parent = root + s->parent;
        int *head = &parent->child;
        for (int j = *head; j; j = root[j].next)
            if (root[j].size == s->size && !memcmp(root[j].name, s->name, s->size))
                return 0;
        s->next = *head;
        *head = i;
        if (s->slot >= 0) {
            s->needs = BIT(s->slot);
            if (slots & s->needs) return 0;
            slots |= s->needs;
        }
    }
    for (int i = p->count-1; i; i--) {
        if (!root[i].needs) return 0;
        root[root[i].parent].needs |= root[i].needs;
    }
    Py_ssize_t size = PyBytes_GET_SIZE(code);
    if (!size || size > 2*WORDS || size % 2) return 0;
    p->size = (int)size;
    memcpy(p->code, PyBytes_AS_STRING(code), size);
    int depth = 0;
    for (int i = 0; i < size; i += 2) {
        unsigned op = p->code[i], arg = p->code[i+1];
        if (op == W_LOAD) {
            if (arg >= DEMAND_SLOTS) return 0;
            used |= BIT(arg);
            depth++;
        }
        else if (arg) return 0;
        else if (op == W_SUM) {
            if (depth != 1 || ++p->outputs > OUTPUTS) return 0;
            depth = 0;
        }
        else if (op >= W_ADD && op <= W_MUL && depth >= 2) depth--;
        else return 0;
    }
    static const uint8_t product[] = {W_LOAD, 0, W_LOAD, 1, W_MUL, 0, W_SUM, 0};
    p->product = size == sizeof(product) && !memcmp(p->code, product, size);
    return !depth && slots && used == slots;
}

static PyObject *
compile_plan(PyObject *module, PyObject *args)
{
    PyObject *edges, *code;
    if (!PyArg_ParseTuple(args, "OO", &edges, &code)) return NULL;
    if (!PyTuple_CheckExact(edges) || !PyBytes_CheckExact(code) ||
        PyTuple_GET_SIZE(edges) >= STATES) {
        PyErr_SetString(PyExc_ValueError, "expected at most 255 transitions and bytes");
        return NULL;
    }
    int n = (int)PyTuple_GET_SIZE(edges) + 1;
    Program *p = PyMem_Calloc(1, sizeof(*p) + n * sizeof(State));
    if (!p) return PyErr_NoMemory();
    p->count = n;
    if (!validate(p, edges, code)) {
        PyMem_Free(p);
        if (!PyErr_Occurred()) PyErr_SetString(PyExc_ValueError, "invalid demand program");
        return NULL;
    }
    PyObject *result = PyCapsule_New(p, PROGRAM, release);
    if (!result) PyMem_Free(p);
    else p->owner = Py_NewRef(args);
    return result;
}

/* Only the XML binding has a record name and attribute placement. */
typedef struct {
    PyObject_HEAD
    PyObject *owner;
    Row row;
    State record;
    uint32_t attributes;
    Py_ssize_t depth, skip;
    int state, failed, pending, digits, sign;
    int64_t magnitude;
} Target;

static inline int
match(State *s, const char *raw, Py_ssize_t n, int brace)
{
    return s->size == n + brace && (!brace || s->name[0] == '{') &&
           !memcmp(s->name + brace, raw, n);
}

static int
advance(Target *t, int edge, const char *raw, uint32_t allowed)
{
    if (!edge) return 0;
    Py_ssize_t n = (Py_ssize_t)strlen(raw);
    int brace = memchr(raw, '}', n) != NULL;
    while (edge) {
        State *s = &t->row.p->states[edge];
        if ((s->needs & allowed & ~t->row.seen) && match(s, raw, n, brace)) return edge;
        edge = s->next;
    }
    return 0;
}

static void
begin_number(Target *t, int slot)
{
    t->pending = slot;
    t->digits = t->sign = 0;
    t->magnitude = 0;
}

static int
consume(PyObject *obj, const char *data, Py_ssize_t n, int direct)
{
    Target *t = (Target *)obj;
    if (t->failed || t->pending < 0) return 1;
    for (Py_ssize_t i = 0; i < n; i++) {
        if (!t->digits && !t->sign && (data[i] == '+' || data[i] == '-')) {
            t->sign = data[i] == '-' ? -1 : 1;
            continue;
        }
        unsigned digit = (unsigned)(data[i] - '0');
        if (digit > 9 || t->digits == 18) {
            t->failed = 1;
            break;
        }
        t->magnitude = 10*t->magnitude + digit;
        t->digits++;
    }
    return 1;
}

static void
commit_number(Target *t)
{
    if (!t->digits) t->failed = 1;
    put_integer(&t->row, t->pending, t->sign < 0 ? -t->magnitude : t->magnitude);
    t->pending = -1;
}

static void
enter(PyObject *obj, const char *name, const char **attrs)
{
    Target *t = (Target *)obj;
    if (++t->depth == 1 || t->failed || t->skip) return;
    State *states = t->row.p->states;
    if (t->depth == 2) {
        Py_ssize_t n = (Py_ssize_t)strlen(name);
        if (!match(&t->record, name, n, memchr(name, '}', n) != NULL)) {
            t->skip = t->depth;
            return;
        }
        t->row.seen = 0;
        t->state = 0;
    }
    else {
        if (t->pending >= 0) {
            t->failed = 1;  /* Mixed content requires ElementTree text semantics. */
            return;
        }
        int next = advance(t, states[t->state].child, name, ~t->attributes);
        if (!next) {
            t->skip = t->depth;
            return;
        }
        t->state = next;
    }
    State *s = states + t->state;
    if (s->needs & t->attributes) {
        for (; *attrs && (s->needs & t->attributes & ~t->row.seen); attrs += 2) {
            int edge = advance(t, s->child, attrs[0], t->attributes);
            if (edge && states[edge].slot >= 0 &&
                (t->attributes & BIT(states[edge].slot))) {
                begin_number(t, states[edge].slot);
                consume(obj, attrs[1], (Py_ssize_t)strlen(attrs[1]), 1);
                commit_number(t);
                if (t->failed) return;
            }
        }
    }
    if (s->slot >= 0 && !(t->row.seen & BIT(s->slot))) begin_number(t, s->slot);
}

static int
leave(PyObject *obj)
{
    Target *t = (Target *)obj;
    if (t->skip == t->depth) t->skip = 0;
    else if (!t->failed && !t->skip && t->depth >= 2) {
        if (t->pending >= 0) commit_number(t);
        if (t->depth == 2) {
            if (!t->failed && !reduce_row(&t->row)) t->failed = 1;
        }
        else t->state = t->row.p->states[t->state].parent;
    }
    t->depth--;
    return 0;
}

static PyObject *
close_target(Target *t, PyObject *ignored)
{
    if (t->depth || t->failed) Py_RETURN_NOTIMPLEMENTED;
    return finish_row_sums(&t->row);
}

static PyObject *
unexpected(Target *t, PyObject *args)
{
    t->failed = 1;
    Py_RETURN_NONE;
}

static void
dispose(Target *t)
{
    Py_DECREF(t->owner);
    Py_TYPE(t)->tp_free((PyObject *)t);
}

static PyMethodDef callbacks[] = {
    {"start", (PyCFunction)unexpected, METH_VARARGS, NULL},
    {"end", (PyCFunction)unexpected, METH_O, NULL},
    {"data", (PyCFunction)unexpected, METH_O, NULL},
    {"close", (PyCFunction)close_target, METH_NOARGS, NULL},
    {NULL}
};

static PyTypeObject TargetType = {
    PyVarObject_HEAD_INIT(NULL, 0)
    .tp_name = "_unified.Target",
    .tp_basicsize = sizeof(Target),
    .tp_flags = Py_TPFLAGS_DEFAULT,
    .tp_dealloc = (destructor)dispose,
    .tp_methods = callbacks
};

static PyObject *
new_target(PyObject *module, PyObject *args)
{
    PyObject *owner, *record;
    unsigned attributes;
    if (!PyArg_ParseTuple(args, "OOI", &owner, &record, &attributes)) return NULL;
    if (!PyUnicode_CheckExact(record) || !PyUnicode_GET_LENGTH(record)) {
        PyErr_SetString(PyExc_ValueError, "invalid XML record name");
        return NULL;
    }
    Program *p = PyCapsule_GetPointer(owner, PROGRAM);
    if (!p) return NULL;
    Target *t = (Target *)TargetType.tp_alloc(&TargetType, 0);
    if (!t) return NULL;
    t->owner = Py_NewRef(args);
    if (!set_name(&t->record, record)) {
        Py_DECREF(t);
        return NULL;
    }
    t->attributes = attributes;
    t->row.p = p;
    t->pending = -1;
    return (PyObject *)t;
}

static int
prepare(PyObject *obj)
{
    return 0;
}

#include "csv_rows.h"

static PyMethodDef methods[] = {
    {"compile", compile_plan, METH_VARARGS, NULL},
    {"target", new_target, METH_VARARGS, NULL},
    {"csv", csv_rows, METH_VARARGS, NULL},
    {NULL}
};
static struct PyModuleDef module = {
    PyModuleDef_HEAD_INIT, "_unified", NULL, -1, methods
};

PyMODINIT_FUNC
PyInit__unified(void)
{
    static const TextSink text = {&TargetType, consume};
    static const EventSink events = {&TargetType, prepare, enter, leave};
    if (PyType_Ready(&TargetType) < 0) return NULL;
    PyObject *mod = PyModule_Create(&module);
    if (!mod) return NULL;
    if (PyModule_Add(mod, "TEXT", PyCapsule_New((void *)&text, TEXT_SINK_NAME, NULL)) < 0 ||
        PyModule_Add(mod, "EVENTS", PyCapsule_New((void *)&events, EVENT_SINK_NAME, NULL)) < 0) {
        Py_DECREF(mod);
        return NULL;
    }
    return mod;
}
