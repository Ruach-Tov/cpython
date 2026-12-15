/* Directly consume a simple integer when the standard demand scanner
 * needs only a field. Leave other tokens, hooks and errors to its normal
 * grammar. The caller still checks the object delimiter. */
static inline int
simple_integer(Row *row, int slot, const unsigned char *s,
               Py_ssize_t start, Py_ssize_t end, Py_ssize_t *next)
{
    int negative = s[start] == '-';
    Py_ssize_t digits = start + negative;
    if (digits > end || (unsigned)(s[digits]-'0') > 9) return 0;
    Py_ssize_t i = digits;
    int check = (row->p->checks & BIT(slot)) != 0;
    uint64_t value = 0;
    if (check) {
        while (i <= end && (unsigned)(s[i]-'0') <= 9) i++;
    }
    else {
        while (i <= end && (unsigned)(s[i]-'0') <= 9 && i-digits < 19)
            value = 10*value + (s[i++] - '0');
    }
    if (i > end || (s[i] != ',' && s[i] != '}') ||
        (i-digits > 1 && s[digits] == '0') || i-digits > 19) return 0;
    if (check) {
        if (i-digits == 19 && memcmp(s+digits,decimal_limit(negative),19)>0) return 0;
        mark_checked(row,slot);
    }
    else {
        int64_t x;
        if (!signed_magnitude(value,negative,&x)) return 0;
        put_integer(row,slot,x);
    }
    *next = i;
    return 1;
}
