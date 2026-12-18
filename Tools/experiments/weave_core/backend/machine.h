/* Shared, producer-independent reduction state. Include after weave.h. */
enum { STATES = 256, DEMAND_SLOTS = 32, OUTPUTS = 16, WORDS = 256 };
enum { W_ZERO = 6, W_CHECK = 7 };
#define PROGRAM "_weave_core.records.v1"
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
    uint32_t possible, required, waiting, enabled;
} Decision;

typedef struct {
    PyObject *owner;
    Decision *table;
    uint8_t stride[DEMAND_SLOTS];
    uint8_t comparison[DEMAND_SLOTS];  /* zero for truth, otherwise Py_* + 1 */
    int64_t threshold[DEMAND_SLOTS];
    int count, outputs, size, product, guard, withdraw;
    uint32_t checks, tests, operands[OUTPUTS], zero_if[OUTPUTS];
    uint16_t start[OUTPUTS+1];
    uint8_t roots[OUTPUTS], graph[64][3];
    int nodes, flat;
    uint32_t buckets[32];
    uint8_t edges[DEMAND_SLOTS];
    uint8_t code[2 * WORDS];
    State states[];
} Program;

typedef struct {
    Program *p;
    uint32_t seen, invalid, possible, required, waiting, enabled;
    int dirty, index;
    int64_t values[DEMAND_SLOTS], totals[OUTPUTS];
    uint32_t carried;
    PyObject *wide[OUTPUTS];
#ifdef DEMAND_COUNTS
    unsigned long long stored, deferred, resumed, rejected, reduced;
#endif
} Row;

#ifdef DEMAND_COUNTS
#  define COUNT(row, field) ((row)->field++)
#else
#  define COUNT(row, field) ((void)0)
#endif

/* Keep the original integer for arithmetic. Only the decision table
   consumes the predicate bit, including when a duplicate replaces a key. */
static inline int
test_value(const Program *p, int slot, int64_t value)
{
    int op = p->comparison[slot];
    if (!op) return value != 0;
    int64_t rhs = p->threshold[slot];
    switch (op - 1) {
        case Py_LT: return value < rhs;
        case Py_LE: return value <= rhs;
        case Py_EQ: return value == rhs;
        case Py_NE: return value != rhs;
        case Py_GT: return value > rhs;
        default: return value >= rhs;
    }
}

/* Evaluate the continuations bottom up, once per change in known tests.
   A later false in (a and b) can retire payloads before a arrives.
   The read of a still matters: it could raise. Track that separately. */
static inline void
decide(Row *r)
{
    if (!r->dirty) return;
    const Program *p = r->p;
    /* Unconditional single-result plans have a constant decision.
       No graph walk or table lookup is needed on any row. */
    if (p->outputs == 1 && p->roots[0] == 1) {
        r->possible = r->required = p->operands[0];
        r->waiting = r->dirty = 0;
        r->enabled = 1;
        return;
    }
    if (p->table) {
        const Decision *d = p->table + r->index;
        r->possible = d->possible;
        r->required = d->required;
        r->waiting = d->waiting;
        r->enabled = d->enabled;
        r->dirty = 0;
        return;
    }
    enum { NO = 1, YES = 2 };
    uint8_t outcomes[66] = {NO, YES};
    uint32_t waiting[66];
    waiting[0] = waiting[1] = 0;
    for (int i = 0; i < p->nodes; i++) {
        const uint8_t *node = p->graph[i];
        unsigned slot = node[0], lo = node[1], hi = node[2];
        if ((r->seen & ~r->invalid) & BIT(slot)) {
            unsigned next = test_value(p, slot, r->values[slot]) ? hi : lo;
            outcomes[i+2] = outcomes[next];
            waiting[i+2] = waiting[next];
        }
        else {
            outcomes[i+2] = outcomes[lo] | outcomes[hi];
            waiting[i+2] = waiting[lo] | waiting[hi] | BIT(slot);
        }
    }
    r->possible = r->required = r->waiting = r->enabled = 0;
    for (int i = 0; i < p->outputs; i++) {
        int root = p->roots[i];
        r->waiting |= waiting[root];
        if (outcomes[root] & YES) r->possible |= p->operands[i];
        if (outcomes[root] == YES) {
            r->enabled |= BIT(i);
            r->required |= p->operands[i];
        }
    }
    r->dirty = 0;
}

static inline void
reset_row(Row *r)
{
    r->index = 0;
    r->seen = r->invalid = 0;
    r->dirty = 1;
}

/* JSON replacement can invalidate a whole subtree, including tests. */
static inline void
forget(Row *r, uint32_t mask)
{
    uint32_t old = mask & r->p->tests & r->seen;
    while (old) {
        int i = __builtin_ctz(old);
        old &= old - 1;
        r->index -= r->p->stride[i] * (1 + test_value(r->p, i, r->values[i]));
        r->dirty = 1;
    }
    r->seen &= ~mask;
}

static inline uint32_t
wanted(Row *r)
{
    if (!r->p->withdraw) return UINT32_MAX;
    decide(r);
    return r->possible | r->waiting;
}

static inline int
delay_slot(Row *r, int slot)
{
    if (!r->p->withdraw || (r->p->tests & BIT(slot))) return 0;
    decide(r);
    return !(r->required & BIT(slot));
}

#include "pycore_long.h"
#include "validation.h"

static inline void
put_integer(Row *t, int slot, int64_t value)
{
    if (t->p->tests & BIT(slot)) {
        t->index += t->p->stride[slot] * (1 + test_value(t->p, slot, value));
        t->dirty = 1;
    }
    else COUNT(t, stored);
#ifdef WEAVE_AUDIT
    computed_fields++;
#endif
    t->values[slot] = value;
    t->seen |= BIT(slot);
}

#include "continuation.h"

/* Return -1 for errors, 0 for replay, 1 for a completed row. */
static int
reduce_row(Row *t)
{
    Program *p = t->p;
    decide(t);
    if (t->waiting || (t->required & (~t->seen | t->invalid))) return 0;
    if (!t->enabled) {
        COUNT(t, rejected);
        return 1;
    }
    COUNT(t, reduced);
    AUDIT(accepted);
    if (p->product) {
        int64_t value;
        if (__builtin_mul_overflow(t->values[0], t->values[1], &value))
            return resume_expression(t, 0, 4, t->values, 2);
        AUDIT(completed);
        return accumulate(t, 0, value);
    }
    int64_t stack[WORDS];
    uint32_t active = t->enabled;
    while (active) {
        int out = __builtin_ctz(active);
        active &= active - 1;
        /* Required fields were validated above, even for a zero term. */
        uint32_t proof = p->zero_if[out];
        while (proof && t->values[__builtin_ctz(proof)] != 0)
            proof &= proof - 1;
        if (proof) continue;
        int top = 0;
        for (int i = p->start[out]; i < p->start[out+1]; i += 2) {
            int op = p->code[i];
            if (op == W_LOAD) stack[top++] = t->values[p->code[i+1]];
            else if (op == W_ZERO) stack[top++] = 0;
            else if (op == W_SUM) {
                if (accumulate(t, out, stack[--top]) < 0) return -1;
            }
            else {
                int64_t b = stack[top-1], a = stack[top-2], next;
                if (op == W_ADD ? __builtin_add_overflow(a, b, &next) :
                    op == W_SUB ? __builtin_sub_overflow(a, b, &next) :
                                  __builtin_mul_overflow(a, b, &next)) {
                    if (resume_expression(t, out, i, stack, top) < 0) return -1;
                    break;
                }
                AUDIT(completed);
                stack[top-2] = next;
                top--;
            }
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
        PyObject *v = exact_total(t, i);
        if (!v) {
            Py_DECREF(values);
            return NULL;
        }
        PyTuple_SET_ITEM(values, i, v);
    }
#ifdef DEMAND_COUNTS
    return Py_BuildValue("(NKKKKK)", values, t->stored, t->deferred, t->resumed,
                         t->rejected, t->reduced);
#else
    return values;
#endif
}

