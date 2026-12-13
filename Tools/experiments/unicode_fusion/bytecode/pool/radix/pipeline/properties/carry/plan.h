/* Included by properties.c. Only ASCII absence is represented. */
typedef struct {
    uint64_t bits[2];
} Alphabet;

static inline void
add_char(Alphabet *a, Py_UCS4 c)
{
    if (c < 128) {
        a->bits[c >> 6] |= UINT64_C(1) << (c & 63);
    }
}

static inline void
include_chars(Alphabet *a, Alphabet b)
{
    a->bits[0] |= b.bits[0];
    a->bits[1] |= b.bits[1];
}

static inline int
disjoint(Alphabet a, Alphabet b)
{
    return !((a.bits[0] & b.bits[0]) | (a.bits[1] & b.bits[1]));
}

static Alphabet
text_chars(PyObject *s)
{
    Alphabet a = {0};
    int kind = PyUnicode_KIND(s);
    const void *data = PyUnicode_DATA(s);
    Py_ssize_t n = PyUnicode_GET_LENGTH(s);
    for (Py_ssize_t i = 0; i < n; i++) {
        add_char(&a, PyUnicode_READ(kind, data, i));
    }
    return a;
}

static const char *const spellings[] = {
    "-0123456789", "-+0123456789.einfa", "None", "True", "False"
};
enum { INTEGER, FLOATING, NONE_VALUE, TRUE_VALUE, FALSE_VALUE, NALPHABETS };
static Alphabet scalar_chars[NALPHABETS];

typedef struct {
    PyObject_HEAD
    Alphabet possible;
    PyObject *sep;
    PyObject *fields;
    PyObject *result;
    int depth;
} Plan;

static PyTypeObject PlanType;
#define IS_PLAN(x) Py_IS_TYPE((x), &PlanType)

static void
plan_dealloc(PyObject *self)
{
    Plan *plan = (Plan *)self;
    Py_XDECREF(plan->sep);
    Py_XDECREF(plan->fields);
    Py_XDECREF(plan->result);
    PyObject_Del(self);
}

/* Shared realization path for the eager control and deferred producer. */
static PyObject *
render_fields(PyObject *sep, PyObject *fields)
{
    Py_ssize_t n = PyTuple_GET_SIZE(fields);
    PyObject *parts = PyTuple_New(n);
    if (parts == NULL) {
        return NULL;
    }
    for (Py_ssize_t i = 0; i < n; i++) {
        PyObject *v = PyTuple_GET_ITEM(fields, i);
        PyObject *part = PyObject_Str(v);
        if (part == NULL) {
            Py_DECREF(parts);
            return NULL;
        }
        PyTuple_SET_ITEM(parts, i, part);
    }
    PyObject *result = PyUnicode_Join(sep, parts);
    Py_DECREF(parts);
    return result;
}

static PyObject *
render_plan(PyObject *self)
{
    Plan *plan = (Plan *)self;
    if (plan->result == NULL) {
        PyObject *s = render_fields(plan->sep, plan->fields);
        if (s == NULL) {
            return NULL;
        }
        /* An allocation may have allowed re-entry. */
        Py_XSETREF(plan->result, s);
    }
    return Py_NewRef(plan->result);
}

static PyObject *
is_rendered(PyObject *self, void *closure)
{
    return PyBool_FromLong(((Plan *)self)->result != NULL);
}

static PyGetSetDef plan_getset[] = {
    {"rendered", is_rendered, NULL, NULL, NULL},
    {NULL}
};

static PyTypeObject PlanType = {
    PyVarObject_HEAD_INIT(NULL, 0)
    .tp_name = "_properties.Plan",
    .tp_basicsize = sizeof(Plan),
    .tp_flags = Py_TPFLAGS_DEFAULT | Py_TPFLAGS_DISALLOW_INSTANTIATION,
    .tp_dealloc = plan_dealloc,
    .tp_str = render_plan,
    .tp_getset = plan_getset,
};

static int
valid_inputs(PyObject *const *args, Py_ssize_t n)
{
    if (n != 2 || !PyUnicode_CheckExact(args[0]) || !PyTuple_CheckExact(args[1])) {
        PyErr_SetString(PyExc_TypeError, "expected exact str separator and tuple");
        return 0;
    }
    return 1;
}

static PyObject *
eager(PyObject *self, PyObject *const *args, Py_ssize_t n)
{
    return valid_inputs(args, n) ? render_fields(args[0], args[1]) : NULL;
}

/* None means decline. Never defer user-defined conversions or retain
   mutable inputs. Bound depth for synchronous evaluation and destruction. */
static PyObject *
defer_join(PyObject *self, PyObject *const *args, Py_ssize_t n)
{
    if (!valid_inputs(args, n)) {
        return NULL;
    }
    PyObject *fields = args[1];
    Py_ssize_t count = PyTuple_GET_SIZE(fields);
    Alphabet possible = {0};
    int depth = 1;
    if (count > 1) {
        possible = text_chars(args[0]);
    }
    for (Py_ssize_t i = 0; i < count; i++) {
        PyObject *v = PyTuple_GET_ITEM(fields, i);
        if (IS_PLAN(v)) {
            Plan *child = (Plan *)v;
            if (child->depth >= 32) {
                Py_RETURN_NONE;
            }
            if (depth <= child->depth) {
                depth = child->depth + 1;
            }
            include_chars(&possible, child->possible);
        }
        else if (PyUnicode_CheckExact(v)) {
            include_chars(&possible, text_chars(v));
        }
        else if (PyFloat_CheckExact(v)) {
            include_chars(&possible, scalar_chars[FLOATING]);
        }
        else if (PyLong_CheckExact(v)) {
            int overflow;
            (void)PyLong_AsLongAndOverflow(v, &overflow);
            if (PyErr_Occurred()) {
                return NULL;
            }
            if (overflow) {
                Py_RETURN_NONE;
            }
            include_chars(&possible, scalar_chars[INTEGER]);
        }
        else if (v == Py_None || PyBool_Check(v)) {
            include_chars(&possible, scalar_chars[v == Py_None ? NONE_VALUE :
                                                 v == Py_True ? TRUE_VALUE : FALSE_VALUE]);
        }
        else {
            Py_RETURN_NONE;
        }
    }
    Plan *plan = PyObject_New(Plan, &PlanType);
    if (plan == NULL) {
        return NULL;
    }
    plan->possible = possible;
    plan->depth = depth;
    plan->sep = Py_NewRef(args[0]);
    plan->fields = Py_NewRef(fields);
    plan->result = NULL;
    return (PyObject *)plan;
}

static int
init_plans(void)
{
    for (int i = 0; i < NALPHABETS; i++) {
        for (const char *s = spellings[i]; *s; s++) {
            add_char(&scalar_chars[i], *s);
        }
    }
    return PyType_Ready(&PlanType);
}
