"""Confirm the last representable slot and guard failures on both sides."""
import ctypes
import json
import sys

counter = (ctypes.c_ulong.in_dll(ctypes.CDLL(None), 'planned_rows')
           if 'count' in sys.argv else None)
def check(rows, expected):
    reference = json.dumps([dict(row.items()) for row in rows])
    if counter:
        counter.value = 0
    assert json.dumps(rows) == reference
    if counter:
        assert counter.value == expected, (counter.value, expected)

for last in (65535, 65536):
    # Repeated references keep the fixture small.
    row = {str(i): i for i in range(last-1)}
    row['a'] = 1
    row['b'] = 2
    for i in range(last-1):
        del row[str(i)]
    check([row]*4, 4 if last == 65535 else 0)

class Example:
    pass

owners = [Example() for i in range(6)]
for i, obj in enumerate(owners):
    obj.x = i
    obj.y = -i
rows = [vars(obj) for obj in owners]
check(rows, 6)
rows[4]['x'] = rows[4].pop('x')
check(rows, 4)
rows[1] = dict(rows[1])
check(rows, 0)

# A non-exact value must abandon the plan before a callback mutates
# later rows. The callback must run once and observe normal order.
rows = [dict(a=i, b=i) for i in range(8)]
rows[5]['a'] = object()
calls = []
def change(value):
    calls.append(value)
    rows[-1].clear()
    return 1
result = json.loads(json.dumps(rows, default=change))
assert calls == [rows[5]['a']] and result[5]['a'] == 1 and result[-1] == {}
print("slot, order, layout and callback checks passed")
