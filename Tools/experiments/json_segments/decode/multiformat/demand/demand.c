#define PY_SSIZE_T_CLEAN
#include <Python.h>
#include "weave.h"
#include "text_sink.h"
#include "event_sink.h"

enum { STATES = 256, SLOTS = 32, OUTPUTS = 16, WORDS = 256 };
#define PROGRAM "weave.demand.v1"
#define BIT(i) (UINT32_C(1) << (i))

/* State zero is the record. Zero links terminate sibling lists. */
typedef struct {
    const char *name;
    Py_ssize_t size;
    uint32_t needs;
    int parent, next, child, attr, slot, is_attr;
} State;

typedef struct {
    PyObject *owner;
    int count, outputs, size;
    uint8_t code[2 * WORDS];
    State states[];
} Program;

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
    s->name = PyUnicode_AsUTF8AndSize(name, &s->size);
    return s->name && s->size > 0;
}

static int
validate(Program *p, PyObject *record, PyObject *edges, PyObject *code)
{
    State *root = p->states;
    root->slot = -1;
    if (!set_name(root, record)) return 0;
    uint32_t slots = 0, used = 0;
    for (int i = 1; i < p->count; i++) {
        PyObject *edge = PyTuple_GET_ITEM(edges, i-1);
        if (!PyTuple_CheckExact(edge) || PyTuple_GET_SIZE(edge) != 4) return 0;
        /* Keep the capsule owner graph limited to exact immutable values. */
        if (!PyLong_CheckExact(PyTuple_GET_ITEM(edge, 0)) ||
            !PyLong_CheckExact(PyTuple_GET_ITEM(edge, 2)) ||
            !PyLong_CheckExact(PyTuple_GET_ITEM(edge, 3))) return 0;
        State *s = root + i;
        PyObject *name;
        if (!PyArg_ParseTuple(edge, "iOii", &s->parent, &name, &s->is_attr, &s->slot) ||
            s->parent < 0 || s->parent >= i || root[s->parent].is_attr ||
            (unsigned)s->is_attr > 1 || s->slot < -1 || s->slot >= SLOTS ||
            !set_name(s, name)) return 0;
        State *parent = root + s->parent;
        int *head = s->is_attr ? &parent->attr : &parent->child;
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
            if (arg >= SLOTS) return 0;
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
    return !depth && slots && used == slots;
}

static PyObject *
compile_plan(PyObject *module, PyObject *args)
{
    PyObject *record, *edges, *code;
    if (!PyArg_ParseTuple(args, "OOO", &record, &edges, &code)) return NULL;
    if (!PyTuple_CheckExact(edges) || !PyBytes_CheckExact(code) ||
        PyTuple_GET_SIZE(edges) >= STATES) {
        PyErr_SetString(PyExc_ValueError, "expected at most 255 transitions and bytes");
        return NULL;
    }
    int n = (int)PyTuple_GET_SIZE(edges) + 1;
    Program *p = PyMem_Calloc(1, sizeof(*p) + n * sizeof(State));
    if (!p) return PyErr_NoMemory();
    p->count = n;
    if (!validate(p, record, edges, code)) {
        PyMem_Free(p);
        if (!PyErr_Occurred()) PyErr_SetString(PyExc_ValueError, "invalid demand program");
        return NULL;
    }
    PyObject *result = PyCapsule_New(p, PROGRAM, release);
    if (!result) PyMem_Free(p);
    else p->owner = Py_NewRef(args);
    return result;
}

typedef struct {
    PyObject_HEAD
    PyObject *owner;
    Program *p;
    Py_ssize_t depth, skip;
    int state, failed, pending, digits, sign;
    uint32_t seen;
    int64_t magnitude, values[SLOTS], totals[OUTPUTS];
} Target;

static int
reduce_row(Target *t)
{
    Program *p = t->p;
    if (t->seen != p->states[0].needs) return 0;
    int64_t stack[WORDS];
    int top = 0, out = 0;
    for (int i = 0; i < p->size; i += 2) {
        int op = p->code[i];
        if (op == W_LOAD) stack[top++] = t->values[p->code[i+1]];
        else if (op == W_SUM) {
            int64_t *v = &t->totals[out++];
            if (__builtin_add_overflow(*v, stack[--top], v)) return 0;
        }
        else {
            int64_t b = stack[--top], *a = &stack[top-1];
            if (op == W_ADD ? __builtin_add_overflow(*a, b, a) :
                op == W_SUB ? __builtin_sub_overflow(*a, b, a) :
                              __builtin_mul_overflow(*a, b, a)) return 0;
        }
    }
    return 1;
}

static inline int
match(State *s, const char *raw, Py_ssize_t n, int brace)
{
    return s->size == n + brace && (!brace || s->name[0] == '{') &&
           !memcmp(s->name + brace, raw, n);
}

static int
advance(Target *t, int edge, const char *raw)
{
    if (!edge) return 0;
    Py_ssize_t n = (Py_ssize_t)strlen(raw);
    int brace = memchr(raw, '}', n) != NULL;
    while (edge) {
        State *s = &t->p->states[edge];
        if ((s->needs & ~t->seen) && match(s, raw, n, brace)) return edge;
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
    t->values[t->pending] = t->sign < 0 ? -t->magnitude : t->magnitude;
    t->seen |= BIT(t->pending);
    t->pending = -1;
}

static void
enter(PyObject *obj, const char *name, const char **attrs)
{
    Target *t = (Target *)obj;
    if (++t->depth == 1 || t->failed || t->skip) return;
    State *states = t->p->states;
    if (t->depth == 2) {
        Py_ssize_t n = (Py_ssize_t)strlen(name);
        if (!match(states, name, n, memchr(name, '}', n) != NULL)) {
            t->skip = t->depth;
            return;
        }
        t->seen = 0;
        t->state = 0;
    }
    else {
        if (t->pending >= 0) {
            t->failed = 1;  /* Mixed content requires ElementTree text semantics. */
            return;
        }
        int next = advance(t, states[t->state].child, name);
        if (!next) {
            t->skip = t->depth;
            return;
        }
        t->state = next;
    }
    State *s = states + t->state;
    if (s->attr) {
        for (; *attrs && (s->needs & ~t->seen); attrs += 2) {
            int edge = advance(t, s->attr, attrs[0]);
            if (edge) {
                begin_number(t, states[edge].slot);
                consume(obj, attrs[1], (Py_ssize_t)strlen(attrs[1]), 1);
                commit_number(t);
                if (t->failed) return;
            }
        }
    }
    if (s->slot >= 0 && !(t->seen & BIT(s->slot))) begin_number(t, s->slot);
}

static int
leave(PyObject *obj)
{
    Target *t = (Target *)obj;
    if (t->skip == t->depth) t->skip = 0;
    else if (!t->failed && !t->skip && t->depth >= 2) {
        if (t->pending >= 0) commit_number(t);
        if (t->depth == 2) {
            if (!t->failed && !reduce_row(t)) t->failed = 1;
        }
        else t->state = t->p->states[t->state].parent;
    }
    t->depth--;
    return 0;
}

static PyObject *
close_target(Target *t, PyObject *ignored)
{
    if (t->depth || t->failed) Py_RETURN_NOTIMPLEMENTED;
    PyObject *values = PyTuple_New(t->p->outputs);
    if (!values) return NULL;
    for (int i = 0; i < t->p->outputs; i++) {
        PyObject *v = PyLong_FromInt64(t->totals[i]);
        if (!v) {
            Py_DECREF(values);
            return NULL;
        }
        PyTuple_SET_ITEM(values, i, v);
    }
    return values;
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
    .tp_name = "_demand.Target",
    .tp_basicsize = sizeof(Target),
    .tp_flags = Py_TPFLAGS_DEFAULT,
    .tp_dealloc = (destructor)dispose,
    .tp_methods = callbacks
};

static PyObject *
new_target(PyObject *module, PyObject *owner)
{
    Program *p = PyCapsule_GetPointer(owner, PROGRAM);
    if (!p) return NULL;
    Target *t = (Target *)TargetType.tp_alloc(&TargetType, 0);
    if (!t) return NULL;
    t->owner = Py_NewRef(owner);
    t->p = p;
    t->pending = -1;
    return (PyObject *)t;
}

static int
prepare(PyObject *obj)
{
    return 0;
}

static PyMethodDef methods[] = {
    {"compile", compile_plan, METH_VARARGS, NULL},
    {"target", new_target, METH_O, NULL},
    {NULL}
};
static struct PyModuleDef module = {
    PyModuleDef_HEAD_INIT, "_demand", NULL, -1, methods
};

PyMODINIT_FUNC
PyInit__demand(void)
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
