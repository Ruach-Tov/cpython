"""Profile the actual RGB helper return values in a separate replay."""
from collections import Counter
import dis
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from measure import digest
from screen_probe import workloads
from terminaltexteffects.utils import colorterm

counts = Counter()


def profile(frame, event, arg):
    if event == 'return' and frame.f_code is colorterm._hex_to_int.__code__:
        eligible = (type(arg) is tuple and len(arg) == 3 and
                    all(type(x) is int and 0 <= x <= 255 for x in arg))
        counts[eligible] += 1


for name, n, fn in workloads():
    if name == 'matrix':
        break
for _ in range(32):
    fn(0)
sys.setprofile(profile)
try:
    data = [fn(i).encode() for i in range(n)]
finally:
    sys.setprofile(None)
if digest(data) != '2adda4ea2e6faa4854bd2c2bc6131e94e00bfbc55b6d2617541fa8843d8de2a8':
    raise ValueError('matrix transcript changed')
print(counts)
print([x.opname for x in dis.get_instructions(colorterm._color, adaptive=True)
       if 'SUBSCR' in x.opname or 'BINARY' in x.opname])
