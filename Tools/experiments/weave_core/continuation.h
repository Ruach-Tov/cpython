/* Row owns a native subtotal and an optional exact integer carry per
 * output. A carry never forces the next row into object arithmetic. */
#ifdef WEAVE_AUDIT
static unsigned long long accepted, resumed, spilled, completed;
#define AUDIT(field) (++field)
#else
#define AUDIT(field) ((void)0)
#endif

static inline int
signed_magnitude(uint64_t mag, int negative, int64_t *value)
{
    if (mag > (uint64_t)INT64_MAX + negative) return 0;
    *value = mag > INT64_MAX ? INT64_MIN :
             negative ? -(int64_t)mag : (int64_t)mag;
    return 1;
}

static void
clear_carries(Row *r)
{
    while (r->carried) {
        int i = __builtin_ctz(r->carried);
        r->carried &= r->carried - 1;
        Py_CLEAR(r->wide[i]);
    }
}

/* Stack rows have several early exits, including malformed input. XML
 * embeds a row in its target and clears that row in the destructor. */
#define OWN_ROW __attribute__((cleanup(clear_carries)))

static inline void
fresh_totals(Row *r)
{
    if (r->carried) clear_carries(r);
    if (r->p->outputs == 1) r->totals[0] = 0;
    else memset(r->totals, 0, sizeof(r->totals));
}

/* Consume v. Keep the native subtotal intact until another spill or
 * finalization. Per-row writers always start with a zero subtotal. */
static int
carry(Row *r, int out, PyObject *v)
{
    if (!v) return -1;
    if (r->wide[out]) {
        PyObject *sum = PyNumber_Add(r->wide[out], v);
        Py_DECREF(v);
        if (!sum) return -1;
        Py_DECREF(r->wide[out]);
        v = sum;
    }
    r->wide[out] = v;
    r->carried |= BIT(out);
    return 1;
}

static inline int
accumulate(Row *r, int out, int64_t value)
{
    int64_t next;
    if (__builtin_add_overflow(r->totals[out], value, &next)) {
        AUDIT(spilled);
        if (carry(r, out, PyLong_FromInt64(r->totals[out])) < 0) return -1;
        next = value;
    }
    r->totals[out] = next;
    return 1;
}

static PyObject *
exact_total(Row *r, int out)
{
    PyObject *v = PyLong_FromInt64(r->totals[out]);
    if (!v || !r->wide[out]) return v;
    PyObject *sum = PyNumber_Add(r->wide[out], v);
    Py_DECREF(v);
    return sum;
}

/* On the first overflowing binary operation only, box the live operand
 * stack before that instruction. Execute the remaining suffix of this
 * output with exact integers. Never re-read a field or repeat a prefix. */
static int
resume_expression(Row *r, int out, int pc, const int64_t *live, int depth)
{
    AUDIT(resumed);
    PyObject *stack[WORDS];
    int top = 0;
    for (; top < depth; top++) {
        stack[top] = PyLong_FromInt64(live[top]);
        if (!stack[top]) goto error;
    }
    Program *p = r->p;
    for (; pc < p->start[out+1]; pc += 2) {
        int op = p->code[pc];
        if (op == W_SUM) {
            assert(top == 1);
            return carry(r, out, stack[0]);
        }
        PyObject *v;
        if (op == W_LOAD || op == W_ZERO) {
            v = PyLong_FromInt64(op == W_ZERO ? 0 : r->values[p->code[pc+1]]);
        }
        else {
            PyObject *b = stack[--top], *a = stack[--top];
            v = op == W_MUL ? PyNumber_Multiply(a,b) :
                op == W_ADD ? PyNumber_Add(a,b) : PyNumber_Subtract(a,b);
            Py_DECREF(a);
            Py_DECREF(b);
        }
        if (!v) goto error;
        stack[top++] = v;
    }
    PyErr_SetString(PyExc_SystemError, "missing terminal sum");
error:
    while (top) Py_DECREF(stack[--top]);
    return -1;
}

static int
write_exact(PyUnicodeWriter *writer, PyObject *v)
{
    PyObject *text = PyLong_Type.tp_repr(v);
    if (!text) return -1;
    int rc = PyUnicodeWriter_WriteStr(writer, text);
    Py_DECREF(text);
    return rc;
}
