#include <stddef.h>
#include "builder.h"

/* An example native caller compiled separately from the builder. */
#define APPEND(call) do { int rc = (call); if (rc != 1) return rc; } while (0)

static int
heading(FusionBuilder *b, PyObject *fields)
{
    APPEND(FUSION_LITERAL(b, "A:"));
    APPEND(fusion_append(b, SLICES, fields));
    return FUSION_LITERAL(b, "\n");
}

static int
body(FusionBuilder *b, PyObject *items, PyObject *document)
{
    APPEND(fusion_append(b, TABLE, items));
    APPEND(FUSION_LITERAL(b, "\n"));
    return fusion_append(b, JSON_VALUE, document);
}

typedef struct {
    PyObject *fields, *items, *doc;
} Page;

static int
append_page(FusionBuilder *b, void *ctx)
{
    Page *page = ctx;
    APPEND(heading(b, page->fields));
    return body(b, page->items, page->doc);
}

PyObject *
fusion_page(PyObject *module, PyObject *const *args, Py_ssize_t n)
{
    if (n != 4 || !PyBool_Check(args[0])) {
        PyErr_SetString(PyExc_TypeError, "page(utf8, fields, items, document)");
        return NULL;
    }
    Page page = {args[1], args[2], args[3]};
    return fusion_build(PyModule_GetState(module), args[0] == Py_True, append_page, &page);
}

typedef struct {
    const char *ops;
    PyObject *const *values;
    Py_ssize_t count, operands;
} Inputs;

static int
append_inputs(FusionBuilder *b, void *ctx)
{
    Inputs *in = ctx;
    Py_ssize_t k = 0;
    for (Py_ssize_t i = 0; i < in->count; i++) {
        FusionOp op;
        switch (in->ops[i]) {
            case 'q': APPEND(FUSION_BEGIN_JSON(b)); continue;
            case 'a': APPEND(FUSION_BEGIN_HTML(b)); continue;
            case 'e': APPEND(FUSION_END(b)); continue;
            case 't': op = TEXT; break;
            case 's': op = SLICES; break;
            case 'h': op = TABLE; break;
            case 'j': op = JSON_VALUE; break;
            default:
                PyErr_Format(PyExc_ValueError, "bad operation at index %zd", i);
                return -1;
        }
        if (k == in->operands) goto mismatch;
        APPEND(fusion_append(b, op, in->values[k++]));
    }
    if (k == in->operands) return 1;
mismatch:
    PyErr_SetString(PyExc_TypeError, "one input per data operation required");
    return -1;
}

PyObject *
fusion_native(PyObject *module, PyObject *const *args, Py_ssize_t n)
{
    if (n < 2 || !PyBool_Check(args[0]) || !PyBytes_CheckExact(args[1])) {
        PyErr_SetString(PyExc_TypeError, "native(utf8, opcode_bytes, one input per opcode)");
        return NULL;
    }
    Inputs in = {PyBytes_AS_STRING(args[1]), args+2, PyBytes_GET_SIZE(args[1]), n-2};
    return fusion_build(PyModule_GetState(module), args[0] == Py_True, append_inputs, &in);
}

/* Example lowering for a known prompt shape. No Python descriptors. */
typedef struct {
    PyObject *turn, *room;
} CavePrompt;

static int
append_prompt(FusionBuilder *b, void *ctx)
{
    CavePrompt *p = ctx;
    APPEND(FUSION_LITERAL(b, "[turn "));
    APPEND(fusion_field(b, FORMAT_DECIMAL, p->turn, 3));
    APPEND(FUSION_LITERAL(b, " | room "));
    APPEND(fusion_field(b, FORMAT_DECIMAL, p->room, 3));
    return FUSION_LITERAL(b, "] >>> ");
}

PyObject *
fusion_prompt(PyObject *module, PyObject *const *args, Py_ssize_t n)
{
    if (n != 3 || !PyBool_Check(args[0])) {
        PyErr_SetString(PyExc_TypeError, "cave_prompt(utf8, turn, room)");
        return NULL;
    }
    CavePrompt ctx = {args[1], args[2]};
    return fusion_build(PyModule_GetState(module), args[0] == Py_True, append_prompt, &ctx);
}

/* A reusable producer owns only exact strings. A slot can refer to a
   positional index or to a keyword. Its cache never points into a call. */
enum { AUTO_FIELD = FORMAT_FLOAT + 1 };
typedef struct {
    PyObject *string;  /* literal, keyword, or NULL for positional */
    Py_ssize_t index;
    uint16_t op, cached;
    int param;
} FieldSlot;

typedef struct {
    PyObject_VAR_HEAD
    FusionDefaults defaults;
    PyObject *fmt;
    int fallback;
    FieldSlot slots[];
} WeavePlan;

typedef struct {
    WeavePlan *plan;
    PyObject *const *args;
    Py_ssize_t nargs;
    PyObject *names;
} Binding;

static void
plan_dealloc(WeavePlan *p)
{
    for (Py_ssize_t i = 0; i < Py_SIZE(p); i++) {
        Py_XDECREF(p->slots[i].string);
    }
    Py_DECREF(p->fmt);
    Py_DECREF(p->defaults.item_separator);
    Py_DECREF(p->defaults.key_separator);
    PyObject_Del(p);
}

static PyObject *
lookup_field(Binding *in, FieldSlot *slot)
{
    if (!slot->string) {
        return slot->index < in->nargs ? in->args[slot->index] : NULL;
    }
    if (!in->names) return NULL;
    for (Py_ssize_t j = 0; j < PyTuple_GET_SIZE(in->names); j++) {
        PyObject *key = PyTuple_GET_ITEM(in->names, j);
        if (!PyUnicode_CheckExact(key)) return NULL;
        if (key == slot->string || PyUnicode_Compare(key, slot->string) == 0) {
            return in->args[in->nargs + j];
        }
    }
    return NULL;
}

static int
append_bound(FusionBuilder *b, void *ctx)
{
    Binding *in = ctx;
    WeavePlan *p = in->plan;
    for (Py_ssize_t i = 0; i < Py_SIZE(p); i++) {
        FieldSlot *slot = &p->slots[i];
        if (slot->op == TEXT) {
            APPEND(fusion_append(b, TEXT, slot->string));
            continue;
        }
        PyObject *v = lookup_field(in, slot);
        if (!v) return 0;
        if (slot->op != AUTO_FIELD) {
            APPEND(fusion_field(b, slot->op, v, slot->param));
            continue;
        }
        /* fusion_field guards the cached type and parameter on every call.
           A decline has appended nothing for this empty spec. */
        if (slot->cached) {
            int rc = fusion_field(b, slot->cached, v, slot->param);
            if (rc < 0) return -1;
            if (rc) continue;
        }
        int op;
        if (PyLong_CheckExact(v)) op = FORMAT_DECIMAL;
        else if (PyFloat_CheckExact(v)) op = FORMAT_FLOAT;
        else if (PyUnicode_CheckExact(v)) op = FORMAT_STRING;
        else return 0;
        if (op == slot->cached) return 0;
        int param = op == FORMAT_FLOAT ? -1 : 0;
        APPEND(fusion_field(b, op, v, param));
        slot->cached = op;
        slot->param = param;
    }
    return 1;
}

static PyObject *
plan_run(WeavePlan *p, PyObject *const *args, Py_ssize_t n, PyObject *names, int utf8)
{
    if (!p->fallback) {
        Binding in = {p, args, n, names};
        PyObject *result = fusion_build(&p->defaults, utf8, append_bound, &in);
        if (result != Py_None) return result;
        Py_DECREF(result);
    }
    /* No callbacks ran on the speculative path. Replay once with CPython,
       including original argument errors and strict UTF-8 failures. */
    PyObject *method = PyObject_GetAttrString(p->fmt, "format");
    if (!method) return NULL;
    PyObject *s = PyObject_Vectorcall(method, args, n, names);
    Py_DECREF(method);
    if (!s || !utf8) return s;
    PyObject *data = PyUnicode_AsUTF8String(s);
    Py_DECREF(s);
    return data;
}

static PyObject *
plan_render(WeavePlan *p, PyObject *const *args, Py_ssize_t n, PyObject *names)
{
    return plan_run(p, args, n, names, 0);
}

static PyObject *
plan_utf8(WeavePlan *p, PyObject *const *args, Py_ssize_t n, PyObject *names)
{
    return plan_run(p, args, n, names, 1);
}

static PyMethodDef plan_methods[] = {
    {"render", _PyCFunction_CAST(plan_render), METH_FASTCALL | METH_KEYWORDS, NULL},
    {"render_utf8", _PyCFunction_CAST(plan_utf8), METH_FASTCALL | METH_KEYWORDS, NULL},
    {NULL}
};

static PyTypeObject PlanType = {
    PyVarObject_HEAD_INIT(NULL, 0)
    .tp_name = "weave.Plan",
    .tp_basicsize = offsetof(WeavePlan, slots),
    .tp_itemsize = sizeof(FieldSlot),
    .tp_flags = Py_TPFLAGS_DEFAULT | Py_TPFLAGS_DISALLOW_INSTANTIATION,
    .tp_dealloc = (destructor)plan_dealloc,
    .tp_methods = plan_methods,
};

PyObject *
fusion_bind_plan(PyObject *module, PyObject *args)
{
    PyObject *fmt, *code;
    if (!PyArg_ParseTuple(args, "OO:_bind_plan", &fmt, &code)) return NULL;
    if (!PyUnicode_CheckExact(fmt) || (code != Py_None && !PyTuple_CheckExact(code))) {
        PyErr_SetString(PyExc_TypeError, "expected exact format string and instruction tuple or None");
        return NULL;
    }
    if (PyType_Ready(&PlanType) < 0) return NULL;
    Py_ssize_t n = code == Py_None ? 0 : PyTuple_GET_SIZE(code);
    if (n > (PY_SSIZE_T_MAX - (Py_ssize_t)sizeof(WeavePlan)) / (Py_ssize_t)sizeof(FieldSlot)) {
        return PyErr_NoMemory();
    }
    WeavePlan *p = PyObject_NewVar(WeavePlan, &PlanType, n);
    if (!p) return NULL;
    FusionDefaults *d = PyModule_GetState(module);
    p->defaults.item_separator = Py_NewRef(d->item_separator);
    p->defaults.key_separator = Py_NewRef(d->key_separator);
    p->fmt = Py_NewRef(fmt);
    p->fallback = code == Py_None;
    memset(p->slots, 0, n * sizeof(FieldSlot));
    for (Py_ssize_t i = 0; i < n; i++) {
        FieldSlot *slot = &p->slots[i];
        PyObject *row = PyTuple_GET_ITEM(code, i);
        if (!PyTuple_CheckExact(row) || PyTuple_GET_SIZE(row) != 3) goto invalid;
        PyObject *op = PyTuple_GET_ITEM(row, 0), *key = PyTuple_GET_ITEM(row, 1);
        PyObject *arg = PyTuple_GET_ITEM(row, 2);
        if (!PyLong_CheckExact(op) || !PyLong_CheckExact(arg)) goto invalid;
        long tag = PyLong_AsLong(op);
        if (tag != TEXT && (tag < FORMAT_DECIMAL || tag > AUTO_FIELD)) goto invalid;
        long param = PyLong_AsLong(arg);
        if (PyErr_Occurred() || param < -64 || param > 64) goto invalid;
        slot->op = tag;
        slot->param = param;
        if (PyUnicode_CheckExact(key)) slot->string = Py_NewRef(key);
        else if (tag != TEXT && PyLong_CheckExact(key)) {
            slot->index = PyLong_AsSsize_t(key);
            if (slot->index < 0) goto invalid;
        }
        else goto invalid;
    }
    return (PyObject *)p;
invalid:
    Py_DECREF(p);
    if (!PyErr_Occurred()) PyErr_SetString(PyExc_ValueError, "invalid Weave instruction");
    return NULL;
}
