"""Compare fixed decimal and scientific conversion with Python float + NumPy."""
import numpy as np
import random
from arrays import Matrix, project

rng = random.Random(477)
p = project(('value','text','v'))
tokens = []
for _ in range(50000):
    digits = str(rng.randrange(1, 10**rng.randint(1, 18)))
    i = rng.randrange(len(digits)+1)
    sign = rng.choice(['-', '', '+'])
    s = sign+digits[:i]+'.'+digits[i:]
    tokens.extend((s, s+'e'+str(rng.randint(-350, 310))))
tokens += ['1.000000059604644775390625000001', '-0.', '0.', '.000000000000001']
doc = 'v\n' + '\n'.join(tokens)
values = [float(v) for v in tokens]
for dtype in ('float32', 'float64'):
    f = Matrix(p, dtype=dtype)
    with np.errstate(over='ignore'):
        expected = np.asarray(values, dtype=dtype)
    assert f.native(doc) == expected.tobytes()
    print(dtype, len(tokens), 'conversions matched')
