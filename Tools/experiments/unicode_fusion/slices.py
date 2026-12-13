"""Copy small slices eagerly to limit retention of large sources."""
from _spans import finish

def part(s, start, stop):
    if type(s) is not str:
        raise TypeError('exact str required')
    lo, hi, _ = slice(start, stop).indices(len(s))
    if hi <= lo:
        return ''
    if hi - lo == len(s):
        return s
    if hi - lo < 64 or hi - lo <= len(s) // 8:
        return s[lo:hi]
    return (s, lo, hi)
