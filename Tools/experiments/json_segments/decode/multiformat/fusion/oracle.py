"""Re-evaluate the v1 corpus from serialized lexemes, correcting double rounding."""
from decimal import Decimal, getcontext
import json
import math
import sys
import numpy as np

getcontext().prec = 1100


def closest(text):
    if text == '':
        return np.float32('nan')
    approx = np.float32(float(text))
    if not approx:
        # Keep the lexical sign when the value rounds to zero.
        if not Decimal(text):
            return approx
    exact = Decimal(text)
    center = Decimal(float(approx))
    if center == exact:
        return approx
    other = np.nextafter(approx, np.float32(math.inf if exact > center else -math.inf))
    a, b = abs(center-exact), abs(Decimal(float(other))-exact)
    return other if b < a or (a == b and int(approx.view('I')) & 1) else approx


changes = 0
for line in sys.stdin:
    csv_doc, json_doc, old, binary64 = json.loads(line)
    rows = json.loads(json_doc, parse_float=str, parse_int=str)
    matrix = []
    for row in rows:
        if int(row['keep']):
            a = closest(row['a'])
            matrix.append([a, closest(row['b']), int(row['units'])*int(row['price']), a])
    data = np.asarray(matrix, dtype='f')
    changes += int((data.view('I').ravel() != np.frombuffer(bytes.fromhex(old),'I')).sum())
    print(json.dumps([csv_doc, json_doc, data.tobytes().hex(), binary64]))
print(changes, 'float32 elements differ from v1 narrowing', file=sys.stderr)
