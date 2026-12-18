#define PY_SSIZE_T_CLEAN
#include "scanner.c"
#include "weave.h"
#include "text_sink.h"
#include "event_sink.h"

#include "sink.h"

static void
release(PyObject *capsule)
{
    Program *p = PyCapsule_GetPointer(capsule, PROGRAM);
    Py_DECREF(p->owner);
    PyMem_Free(p->table);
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
validate(Program *p, PyObject *edges, PyObject *code, PyObject *roots, PyObject *graph)
{
    State *root = p->states;
    root->slot = -1;
    uint32_t slots = 0, used = 0, loaded = 0;
    p->flat = 1;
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
        /* Flat names use one bit per candidate. Expanded names and
           shared path prefixes retain the general traversal. */
        if (s->parent || s->slot < 0 || memchr(s->name, '}', s->size))
            p->flat = 0;
        else {
            p->edges[s->slot] = (uint8_t)i;
            p->buckets[(unsigned char)s->name[0] & 31] |= BIT(s->slot);
        }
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
    uint32_t zero[WORDS];
    int depth = 0;
    for (int i = 0; i < size; i += 2) {
        unsigned op = p->code[i], arg = p->code[i+1];
        if (op == W_CHECK) {
            if (arg >= DEMAND_SLOTS || p->outputs || depth) return 0;
            used |= BIT(arg);
            p->checks |= BIT(arg);
            p->operands[0] |= BIT(arg);
            p->start[0] = (uint16_t)(i + 2);
        }
        else if (op == W_LOAD) {
            if (arg >= DEMAND_SLOTS) return 0;
            if (p->outputs >= OUTPUTS) return 0;
            p->operands[p->outputs] |= BIT(arg);
            used |= BIT(arg);
            loaded |= BIT(arg);
            zero[depth++] = BIT(arg);
        }
        else if (arg) return 0;
        else if (op == W_ZERO) zero[depth++] = 0;
        else if (op == W_SUM) {
            if (depth != 1 || ++p->outputs > OUTPUTS) return 0;
            p->start[p->outputs] = (uint16_t)(i + 2);
            /* One zero input suffices if it annihilates either factor
               or both terms of a sum or difference. */
            p->zero_if[p->outputs-1] = zero[0];
            depth = 0;
        }
        else if (op >= W_ADD && op <= W_MUL && depth >= 2) {
            depth--;
            if (op == W_MUL) zero[depth-1] |= zero[depth];
            else zero[depth-1] &= zero[depth];
        }
        else return 0;
    }
    static const uint8_t product[] = {W_LOAD, 0, W_LOAD, 1, W_MUL, 0, W_SUM, 0};
    p->product = size == sizeof(product) && !memcmp(p->code, product, size);
    if (roots || graph) {
        if (!roots || !graph || p->guard >= 0 || !PyBytes_CheckExact(roots) ||
            !PyBytes_CheckExact(graph) || PyBytes_GET_SIZE(roots) != p->outputs ||
            PyBytes_GET_SIZE(graph) % 3 ||
            PyBytes_GET_SIZE(graph) > (Py_ssize_t)sizeof(p->graph)) return 0;
        p->nodes = (int)PyBytes_GET_SIZE(graph) / 3;
        memcpy(p->graph, PyBytes_AS_STRING(graph), PyBytes_GET_SIZE(graph));
        memcpy(p->roots, PyBytes_AS_STRING(roots), p->outputs);
        for (int i = 0; i < p->nodes; i++) {
            const uint8_t *node = p->graph[i];
            if (node[0] >= DEMAND_SLOTS || node[1] >= i+2 || node[2] >= i+2)
                return 0;  /* Only backward edges. */
            p->tests |= BIT(node[0]);
        }
        for (int i = 0; i < p->outputs; i++)
            if (p->roots[i] >= p->nodes+2) return 0;
    }
    else {
        if (p->guard >= 0) {
            p->nodes = 1;
            p->graph[0][0] = p->guard;
            p->graph[0][2] = 1;
            p->tests = BIT(p->guard);
        }
        memset(p->roots, p->guard >= 0 ? 2 : 1, p->outputs);
    }
    p->withdraw = p->withdraw && p->tests;
    /* Conditional plans can defer operands or reactivate them. Keep
       their existing semantics until they support separate demands. */
    p->checks = p->tests || p->outputs != 1 ? 0 : p->checks & ~loaded;
    used |= p->tests;
    return !depth && p->outputs && used == slots;
}

/* Each predicate is unknown (0), false (1) or true (2). Fill complete
   assignments first. Merge BOTH branches of an unknown, retaining the
   intersection of their operand unions. This also captures a value needed
   by complementary consumers before either consumer is decided. */
static int
compile_table(Program *p)
{
    if (!p->tests || __builtin_popcount(p->tests) > 5) return 1;
    int size = 1;
    for (uint32_t m = p->tests; m; m &= m-1) {
        p->stride[__builtin_ctz(m)] = (uint8_t)size;
        size *= 3;
    }
    p->table = PyMem_Calloc(size, sizeof(Decision));
    if (!p->table) {
        PyErr_NoMemory();
        return 0;
    }
    for (int i = size-1; i >= 0; i--) {
        Decision *d = p->table + i;
        uint32_t unknown = 0;
        for (uint32_t m = p->tests; m; m &= m-1) {
            int k = __builtin_ctz(m);
            if ((i / p->stride[k]) % 3 == 0) unknown |= BIT(k);
        }
        if (unknown) {
            int step = p->stride[__builtin_ctz(unknown)];
            const Decision *a = d + step, *b = a + step;
            d->possible = a->possible | b->possible;
            d->required = a->required & b->required;
            d->enabled = a->enabled & b->enabled;
            d->waiting = a->waiting | b->waiting;
        }
        else {
            for (int out = 0; out < p->outputs; out++) {
                int pc = p->roots[out];
                while (pc >= 2) {
                    const uint8_t *node = p->graph[pc-2];
                    d->waiting |= BIT(node[0]);
                    pc = node[(i / p->stride[node[0]]) % 3];
                }
                if (pc) {
                    d->enabled |= BIT(out);
                    d->possible |= p->operands[out];
                }
            }
            d->required = d->possible;
        }
    }
    /* Keep all read sets during merging, then remove known inputs. */
    for (int i = 0; i < size; i++) {
        for (uint32_t m = p->tests; m; m &= m-1) {
            int k = __builtin_ctz(m);
            if ((i / p->stride[k]) % 3) p->table[i].waiting &= ~BIT(k);
        }
    }
    return 1;
}

static PyObject *
compile_plan(PyObject *module, PyObject *args)
{
    PyObject *edges, *code, *roots = NULL, *graph = NULL;
    PyObject *tests = NULL;
    int guard = -1, withdraw = 1;
    if (!PyArg_ParseTuple(args, "OO|ipOOO", &edges, &code, &guard, &withdraw, &roots, &graph, &tests)) return NULL;
    if (guard < -1 || guard >= DEMAND_SLOTS) {
        PyErr_SetString(PyExc_ValueError, "invalid predicate slot");
        return NULL;
    }
    if (!PyTuple_CheckExact(edges) || !PyBytes_CheckExact(code) ||
        PyTuple_GET_SIZE(edges) >= STATES) {
        PyErr_SetString(PyExc_ValueError, "expected at most 255 transitions and bytes");
        return NULL;
    }
    int n = (int)PyTuple_GET_SIZE(edges) + 1;
    Program *p = PyMem_Calloc(1, sizeof(*p) + n * sizeof(State));
    if (!p) return PyErr_NoMemory();
    p->count = n;
    p->guard = guard;
    p->withdraw = withdraw;
    if (!validate(p, edges, code, roots, graph)) {
        PyMem_Free(p);
        if (!PyErr_Occurred()) PyErr_SetString(PyExc_ValueError, "invalid demand program");
        return NULL;
    }
    if (tests) {
        if (!PyTuple_CheckExact(tests) || PyTuple_GET_SIZE(tests) > DEMAND_SLOTS) {
            PyMem_Free(p);
            PyErr_SetString(PyExc_ValueError, "invalid record comparisons");
            return NULL;
        }
        for (Py_ssize_t i = 0; i < PyTuple_GET_SIZE(tests); i++) {
            PyObject *test = PyTuple_GET_ITEM(tests, i);
            int slot, op;
            long long rhs;
            if (!PyTuple_CheckExact(test) ||
                !PyArg_ParseTuple(test, "iiL", &slot, &op, &rhs) ||
                slot < 0 || slot >= DEMAND_SLOTS || !(p->tests & BIT(slot)) ||
                p->comparison[slot] || op < Py_LT || op > Py_GE) {
                PyMem_Free(p);
                if (!PyErr_Occurred()) PyErr_SetString(PyExc_ValueError, "invalid record test");
                return NULL;
            }
            p->comparison[slot] = op + 1;
            p->threshold[slot] = rhs;
        }
    }
    if (!compile_table(p)) {
        PyMem_Free(p);
        return NULL;
    }
    PyObject *result = PyCapsule_New(p, PROGRAM, release);
    if (!result) {
        PyMem_Free(p->table);
        PyMem_Free(p);
    }
    else p->owner = Py_NewRef(args);
    return result;
}

/* Only the XML binding has a record name and attribute placement. */
typedef struct {
    PyObject_HEAD
    PyObject *owner;
    Row row;
    Sink sink;
    State record;
    uint32_t attributes, remaining;
    Py_ssize_t depth, skip;
    int state, failed, pending, digits, sign;
    uint64_t magnitude;
    int check_only, comparison;
    PyBytesWriter *text;
    uint32_t text_attributes;
    int capture;
    const char *names[DEMAND_SLOTS];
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
    /* The continuation changes only at record entry or field commit. */
    allowed &= t->remaining;
    if (!edge || !allowed) return 0;
    Py_ssize_t n = (Py_ssize_t)strlen(raw);
    Program *p = t->row.p;
    if (p->flat) {
        uint32_t candidates = p->buckets[(unsigned char)raw[0] & 31] & allowed;
        while (candidates) {
            int i = p->edges[__builtin_ctz(candidates)];
            if (match(p->states+i, raw, n, 0)) return i;
            candidates &= candidates - 1;
        }
        return 0;
    }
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
    t->check_only = (t->row.p->checks & BIT(slot)) != 0;
    t->comparison = 0;
    t->digits = t->sign = 0;
    t->magnitude = 0;
}

/* Expat owns the callback buffers. Keep offsets, never pointers, across
   chunks. Reuse one scratch buffer for all selected text in a single row. */
static int
select_text_field(Target *t, const char *name, int attribute)
{
    Output *o = &t->sink.text;
    for (int i = 0; i < o->count; i++) {
        if (!!(t->text_attributes & BIT(i)) == attribute &&
            strcmp(t->names[i], name) == 0) {
            if (o->spans[i].start >= 0) return -1;  /* findtext takes the first */
            o->spans[i] = (Span){PyBytesWriter_GetSize(t->text), 0, 0};
            return i;
        }
    }
    return -1;
}

static void
save_text(Target *t, int slot, const char *data, Py_ssize_t length)
{
    if (PyBytesWriter_WriteBytes(t->text, data, length) < 0) {
        /* The void Expat callback cannot return an allocation exception.
           Abandon the private result and let the original script replay. */
        PyErr_Clear();
        t->failed = 1;
        return;
    }
    t->sink.text.spans[slot].size += length;
}

static int
consume(PyObject *obj, const char *data, Py_ssize_t n, int direct)
{
    Target *t = (Target *)obj;
    if (!t->failed && t->capture >= 0) {
        save_text(t, t->capture, data, n);
        return 1;
    }
    if (t->failed || t->pending < 0 || t->digits < 0) return 1;
    for (Py_ssize_t i = 0; i < n; i++) {
        if (!t->digits && !t->sign && (data[i] == '+' || data[i] == '-')) {
            t->sign = data[i] == '-' ? -1 : 1;
            continue;
        }
        unsigned digit = (unsigned)(data[i] - '0');
        if (digit > 9 || t->digits == 19) {
            t->digits = -1;  /* Invalid input matters only on accepted rows. */
            break;
        }
        if (!t->check_only) t->magnitude = 10*t->magnitude + digit;
        else if (!t->comparison) {
            /* Persist the first differing digit across Expat events. */
            t->comparison = data[i] - decimal_limit(t->sign < 0)[t->digits];
        }
        t->digits++;
    }
    return 1;
}

static void
commit_number(Target *t)
{
    int64_t value;
    if (t->digits <= 0 || (t->check_only
            ? t->digits == 19 && t->comparison > 0
            : !signed_magnitude(t->magnitude, t->sign < 0, &value))) {
        t->row.invalid |= BIT(t->pending);
        t->row.seen |= BIT(t->pending);  /* Preserve first-match semantics. */
    }
    else if (t->check_only) mark_checked(&t->row, t->pending);
    else put_integer(&t->row, t->pending, value);
    if (t->row.p->tests & BIT(t->pending))
        t->remaining = wanted(&t->row) & ~t->row.seen;
    else
        t->remaining &= ~BIT(t->pending);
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
        if (t->text) {
            if (PyBytesWriter_Resize(t->text, 0) < 0) {
                PyErr_Clear();
                t->failed = 1;
                return;
            }
            reset_spans(&t->sink.text);
            for (const char **a = attrs; *a && t->text_attributes; a += 2) {
                int slot = select_text_field(t, a[0], 1);
                if (slot >= 0) save_text(t, slot, a[1], (Py_ssize_t)strlen(a[1]));
                if (t->failed) return;
            }
        }
        reset_row(&t->row);
        t->remaining = wanted(&t->row) & states->needs;
        t->state = 0;
    }
    else {
        if (t->capture >= 0) {
            t->failed = 1;  /* mixed content */
            return;
        }
        if (t->text && t->depth == 3) {
            t->capture = select_text_field(t, name, 0);
            if (t->capture >= 0) return;
        }
        if (!t->remaining) {
            t->skip = t->depth;
            return;
        }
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
        for (; *attrs && (s->needs & t->attributes & t->remaining); attrs += 2) {
            int edge = advance(t, s->child, attrs[0], t->attributes);
            if (edge && states[edge].slot >= 0 &&
                (t->attributes & BIT(states[edge].slot))) {
                begin_number(t, states[edge].slot);
                consume(obj, attrs[1], (Py_ssize_t)strlen(attrs[1]), 1);
                commit_number(t);
                if (t->failed || (!t->remaining)) return;
            }
        }
    }
    if (s->slot >= 0 && (t->remaining & BIT(s->slot))) begin_number(t, s->slot);
}

static int
leave(PyObject *obj)
{
    Target *t = (Target *)obj;
    if (t->skip == t->depth) t->skip = 0;
    else if (t->capture >= 0) t->capture = -1;
    else if (!t->failed && !t->skip && t->depth >= 2) {
        if (t->pending >= 0) commit_number(t);
        if (t->depth == 2) {
            if (!t->failed) {
                if (t->text) t->sink.text.raw = PyBytesWriter_GetData(t->text);
                int rc = accept(&t->sink, &t->row);
                if (rc <= 0) t->failed = 1;
                if (rc < 0) return -1;
            }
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
    t->failed = 1;  /* single-use target */
    return finish(&t->sink, &t->row);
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
    clear_carries(&t->row);
    if (t->text) PyBytesWriter_Discard(t->text);
    if (t->sink.kind == TEXT_OUT) discard_output(&t->sink.text);
    else discard(&t->sink);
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
    .tp_name = "_weave_core._unified.Target",
    .tp_basicsize = sizeof(Target),
    .tp_flags = Py_TPFLAGS_DEFAULT,
    .tp_dealloc = (destructor)dispose,
    .tp_methods = callbacks
};

static PyObject *
new_target(PyObject *module, PyObject *args)
{
    PyObject *owner, *record, *spec = Py_None;
    unsigned attributes, text_attributes = 0;
    if (!PyArg_ParseTuple(args, "OOI|OI", &owner, &record, &attributes,
                          &spec, &text_attributes)) return NULL;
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
    t->capture = -1;
    if (PyTuple_CheckExact(spec) && PyTuple_GET_SIZE(spec) == 2) {
        Output *o = &t->sink.text;
        if (open_output(o, spec, p, NULL) < 0) {
            Py_DECREF(t);
            return NULL;
        }
        t->sink.kind = TEXT_OUT;
        t->text_attributes = text_attributes;
        t->text = PyBytesWriter_Create(0);
        if (!t->text) {
            Py_DECREF(t);
            return NULL;
        }
        for (int i = 0; i < o->count; i++) {
            t->names[i] = PyUnicode_AsUTF8(PyTuple_GET_ITEM(o->keys, i));
            if (!t->names[i]) {
                Py_DECREF(t);
                return NULL;
            }
        }
    }
    else if (bind_sink(&t->sink, p, spec) < 0) {
        Py_DECREF(t);
        return NULL;
    }
    t->pending = -1;
    return (PyObject *)t;
}

static int
prepare(PyObject *obj)
{
    return 0;
}

#define decimal sum_decimal
#include "csv_rows.h"
#undef decimal

/* Diagnostic entry point. Reuse the native transfer function without
   constructing a reader or committing any arithmetic. */
static PyObject *
inspect_decision(PyObject *module, PyObject *args)
{
    PyObject *capsule;
    unsigned known, truth;
    if (!PyArg_ParseTuple(args, "OII", &capsule, &known, &truth)) return NULL;
    Program *p = PyCapsule_GetPointer(capsule, PROGRAM);
    if (!p) return NULL;
    if ((known & ~p->tests) || (truth & ~known)) {
        PyErr_SetString(PyExc_ValueError, "expected only known predicate slots");
        return NULL;
    }
    Row row = {.p = p};
    reset_row(&row);
    for (uint32_t m = known; m; m &= m-1) {
        int i = __builtin_ctz(m);
        put_integer(&row, i, !!(truth & BIT(i)));
    }
    decide(&row);
    return Py_BuildValue("(IIII)", row.required, row.possible,
                         row.waiting, row.enabled);
}

#ifdef WEAVE_AUDIT
static PyObject *
validation_counts(PyObject *module, PyObject *ignored)
{
    return Py_BuildValue("(KK)", checked_fields, computed_fields);
}

static PyObject *
progress(PyObject *module, PyObject *ignored)
{
    return Py_BuildValue("(KKKK)", accepted, resumed, spilled, completed);
}
#endif

static PyMethodDef methods[] = {
#ifdef WEAVE_AUDIT
    {"validation_counts", validation_counts, METH_NOARGS, NULL},
    {"progress", progress, METH_NOARGS, NULL},
#endif
    {"records", records, METH_VARARGS, NULL},
    {"decide", inspect_decision, METH_VARARGS, NULL},
    {"compile", compile_plan, METH_VARARGS, NULL},
    {"target", new_target, METH_VARARGS, NULL},
    {"csv", csv_rows, METH_VARARGS, NULL},
    {NULL}
};
static struct PyModuleDef module = {
    PyModuleDef_HEAD_INIT, "_weave_core._unified", NULL, -1, methods
};

PyMODINIT_FUNC
PyInit__unified(void)
{
    static const TextSink text = {&TargetType, consume};
    static const EventSink events = {&TargetType, prepare, enter, leave};
    if (PyType_Ready(&TargetType) < 0) return NULL;
    PyObject *mod = PyModule_Create(&module);
    if (!mod) return NULL;
    if (PyModule_AddFunctions(mod, speedups_methods) < 0 ||
        _json_exec(mod) < 0 ||
        PyModule_Add(mod, "TEXT", PyCapsule_New((void *)&text, TEXT_SINK_NAME, NULL)) < 0 ||
        PyModule_Add(mod, "EVENTS", PyCapsule_New((void *)&events, EVENT_SINK_NAME, NULL)) < 0) {
        Py_DECREF(mod);
        return NULL;
    }
    return mod;
}
