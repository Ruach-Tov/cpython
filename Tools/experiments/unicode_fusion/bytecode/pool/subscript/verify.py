"""Cross-check results, exception arguments and observable callback order."""
import hashlib
import random

rng = random.Random(131)
h = hashlib.sha256()
events = []


class Hook:
    def __getitem__(self, key):
        events.append(('get', key))
        if len(events) % 5 == 0:
            raise LookupError('stop')
        return self

    def __format__(self, spec):
        events.append(('format', spec))
        return str(len(events))


def outcome(fn, x):
    events.clear()
    try:
        result = fn(x)
    except Exception as e:
        result = (type(e).__name__, e.args)
    h.update(repr((result, events)).encode('utf-8', 'surrogatepass'))


inputs = [(0, -42, 258), (2**70, '🐈', True), (), [11, 7, -1], {0: 9, 1: 5},
          'a\ud800Z', Hook(), (Hook(), 3, 4), None, range(3)]
for _ in range(500):
    fields = []
    for i in range(rng.randint(2, 8)):
        sub = rng.choice(['0', '0', '0', '1', '2', '-1', 'k', '999', 'True', '1:'])
        spec = rng.choice(['', ':d', ':03d', ':064d'])
        fields.append('{x[' + sub + ']' + spec + '}')
    fn = eval('lambda x, k=0: f"' + '|'.join(fields) + '"')
    for x in inputs:
        outcome(fn, x)
print(h.hexdigest())
