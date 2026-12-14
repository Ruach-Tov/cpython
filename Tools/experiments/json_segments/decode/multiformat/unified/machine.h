/* Shared, producer-independent reduction state. Include after weave.h. */
enum { STATES = 256, DEMAND_SLOTS = 32, OUTPUTS = 16, WORDS = 256 };
#define PROGRAM "weave.unified.v1"
#define BIT(i) (UINT32_C(1) << (i))

/* State zero is the record. Zero links terminate sibling lists. */
typedef struct {
    PyObject *key;  /* borrowed from the immutable edge tuple */
    const char *name;
    Py_ssize_t size;
    uint32_t needs;
    int parent, next, child, slot;
} State;

typedef struct {
    PyObject *owner;
    int count, outputs, size, product;
    uint8_t code[2 * WORDS];
    State states[];
} Program;

typedef struct {
    Program *p;
    uint32_t seen;
    int64_t values[DEMAND_SLOTS], totals[OUTPUTS];
} Row;

static inline void
put_integer(Row *t, int slot, int64_t value)
{
    t->values[slot] = value;
    t->seen |= BIT(slot);
}

static int
reduce_row(Row *t)
{
    Program *p = t->p;
    if (t->seen != p->states[0].needs) return 0;
    if (p->product) {
        int64_t value;
        return !__builtin_mul_overflow(t->values[0], t->values[1], &value) &&
               !__builtin_add_overflow(t->totals[0], value, &t->totals[0]);
    }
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

static PyObject *
finish_row_sums(Row *t)
{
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

