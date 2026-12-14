import ctypes, hashlib, csv
from cases import make
lib = ctypes.CDLL(None)
rows, fields = [ctypes.c_ulong.in_dll(lib, 'planned_' + x) for x in ('rows','fields')]
print('case,rows,fields')
for record in csv.DictReader(open('increment.csv')):
    name = record['case']
    fn = make(name)
    rows.value = fields.value = 0
    data = fn()
    counts = rows.value, fields.value
    assert hashlib.sha256(repr(data).encode()).hexdigest() == record['sha256']
    if name in ('starlette','rows4','late','early','distinct','escaped'):
        assert counts[0] == dict(starlette=32,rows4=4,late=63).get(name,0)
    print(name, *counts, sep=',')
