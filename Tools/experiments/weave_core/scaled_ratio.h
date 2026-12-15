/* Exact c * 10**e / d. A denominator of one restores the decimal path.
 * Work on temporaries so that promotion always sees the original stack. */
static UWide
gcd_wide(UWide a, UWide b)
{
    while (b) {
        UWide r = a % b;
        a = b;
        b = r;
    }
    return a;
}

static int
reduce_ratio(Wide n, UWide d, int e, int negzero, Number *out)
{
    if (!n) return normalize(0, 0, negzero, out);
    UWide g = gcd_wide(n < 0 ? 0-(UWide)n : (UWide)n, d);
    n /= (Wide)g;
    d /= g;
    /* Absorb factors of two and five into the decimal scale. */
    while (d % 2 == 0 || d % 5 == 0) {
        int f = d % 2 == 0 ? 2 : 5;
        d /= f;
        if (__builtin_mul_overflow(n, 10/f, &n)) return 0;
        e--;
    }
    if (d > UINT16_MAX || !normalize(n, e, 0, out)) return 0;
    out->denominator = d;
    return 1;
}

static int
ratio_op(int op, Number a, Number b, Number *out)
{
    Wide x = a.coefficient, y = b.coefficient;
    UWide d = (UWide)a.denominator * b.denominator;
    if (op == MUL)
        return reduce_ratio(x*y, d, a.exponent+b.exponent, a.negative^b.negative, out);
    if (op == DIV) {
        if (!y) return 0;
        x *= b.denominator;
        return reduce_ratio(y < 0 ? -x : x, (UWide)a.denominator*magnitude(b),
                            a.exponent-b.exponent, a.negative^b.negative, out);
    }
    if (!y) { *out = a; return 1; }
    if (op == SUB) y = -y;
    if (!x) return reduce_ratio(y, b.denominator, b.exponent, 0, out);
    x *= b.denominator;
    y *= a.denominator;
    int e = Py_MIN(a.exponent, b.exponent);
    for (int i = e; i < a.exponent; i++)
        if (__builtin_mul_overflow(x, 10, &x)) return 0;
    for (int i = e; i < b.exponent; i++)
        if (__builtin_mul_overflow(y, 10, &y)) return 0;
    Wide sum;
    if (__builtin_add_overflow(x, y, &sum)) return 0;
    return reduce_ratio(sum, d, e, 0, out);
}

/* Materialize a reduced numerator and denominator for text only. */
static int
pair64(Number a, uint64_t *n, uint64_t *d)
{
    *n = magnitude(a);
    *d = a.denominator;
    for (int i = 0; i < a.exponent; i++)
        if (__builtin_mul_overflow(*n, 10, n)) return 0;
    for (int i = 0; i > a.exponent; i--) {
        unsigned g = gcd_wide(*n, 10);
        *n /= g;
        if (__builtin_mul_overflow(*d, 10/g, d)) return 0;
    }
    return 1;
}
