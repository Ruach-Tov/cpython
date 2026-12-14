"""Isolated Python and NumPy oracle. Emit expected native bytes as hex."""
import csv
import io
import json
import random
import numpy as np

rng = random.Random(142)
special = ['0', '-0.0', '1e-45', '0.1', '1e-326', '5e-324', '1e-310', '1e-15',
           '16777217', '9007199254740993', '3.4028234e38', '1.17549435e-38',
           '1.000000059604644775390625', '-2.675', '+.3', '1.', '']
for batch in range(120):
    rows = []
    for i in range(100):
        value = (rng.choice(special) if i % 4 == 0 else
                 str(rng.randrange(-10**14, 10**14)) + 'e' + str(rng.randrange(-50, 23))
                 if i % 4 == 1 else
                 f'{rng.randrange(-10**5,10**5)}.{rng.randrange(10**9):09d}')
        r = dict(keep=int(i%5 != 0), a=value, b=rng.uniform(-1000,1000),
                 units=rng.randrange(-1000,1000), price=rng.randrange(1000))
        if i % 5 == 0:
            r['a'] = 'invalid but rejected'
        if i % 7 == 0 and value not in ('', '+.3', '1.', '9007199254740993') and r['keep']:
            r['a'] = float(value)
        rows.append(r)
    keys = list(rows[0])
    rng.shuffle(keys)
    rows = [{k:r[k] for k in keys} for r in rows]
    buf = io.StringIO(newline='')
    w = csv.DictWriter(buf, keys)
    w.writeheader()
    w.writerows(rows)
    values = []
    for r in rows:
        if r['keep']:
            a = np.nan if r['a'] == '' else float(r['a'])
            values.append((a, float(r['b']), r['units'] * r['price'], a))
    expected = [np.asarray(values, dtype=t).tobytes().hex() for t in ('float32','float64')]
    print(json.dumps([buf.getvalue(), json.dumps(rows), *expected]))
