/* A validation-only slot can be marked seen, never read. The compiler
 * removes every LOAD and predicate dependency from this mask. */
#ifdef WEAVE_AUDIT
static unsigned long long checked_fields, computed_fields;
#endif

static inline void
mark_checked(Row *row, int slot)
{
#ifdef WEAVE_AUDIT
    checked_fields++;
#endif
    row->seen |= BIT(slot);
}

static inline const char *
decimal_limit(int negative)
{
    return negative ? "9223372036854775808" : "9223372036854775807";
}

/* The standard CSV fast path already declines unusual syntax and >19
 * digits. Preserve that boundary, including leading zeros and signs. */
static inline int
valid_cell(const char *s, Py_ssize_t n)
{
    int negative = n && *s == '-';
    if (negative || (n && *s == '+')) { s++; n--; }
    if (!n || n > 19) return 0;
    for (Py_ssize_t i = 0; i < n; i++)
        if ((unsigned)(s[i] - '0') > 9) return 0;
    return n < 19 || memcmp(s, decimal_limit(negative), 19) <= 0;
}

/* JSON grammar has already validated all digits. */
static inline int
valid_magnitude(int kind, const void *data, Py_ssize_t start, Py_ssize_t n,
                int negative)
{
    if (n != 19) return n < 19;
    const char *limit = decimal_limit(negative);
    for (int i = 0; i < 19; i++) {
        Py_UCS4 c = PyUnicode_READ(kind, data, start+i);
        if (c != (unsigned)limit[i]) return c < (unsigned)limit[i];
    }
    return 1;
}

/* Exact PyLong. Compare limbs with the signed boundary in place.
 * 2**63 is the sole permitted magnitude with bit length 64. */
static inline int
valid_long(PyLongObject *x)
{
    const Py_ssize_t high = 63 / PyLong_SHIFT;
    const digit boundary = (digit)1 << (63 % PyLong_SHIFT);
    Py_ssize_t n = _PyLong_DigitCount(x);
    if (n != high+1) return n <= high;
    const digit *a = x->long_value.ob_digit;
    if (a[high] != boundary) return a[high] < boundary;
    if (!_PyLong_IsNegative(x)) return 0;
    for (Py_ssize_t i = 0; i < high; i++)
        if (a[i]) return 0;
    return 1;
}
