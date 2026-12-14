import json, runpy
prior = runpy.run_path('SC/cases.py')['make']

def make(name):
    if name.startswith('rows'):
        n = int(name[4:])
    elif name in ('early','late','distinct','wide','escaped','mixed','unicode'):
        n = 64
    else:
        return prior(name)
    keys = ['account', 'balance', 'active', 'note']
    if name == 'wide':
        keys = ['field%d' % i for i in range(32)]
    if name == 'escaped':
        keys[0] = 'account\n'
    rows = []
    for i in range(n):
        k = keys
        if (name == 'early' and i == 1) or (name == 'late' and i == n-1):
            k = keys[::-1]
        if name == 'distinct':
            k = [x.encode().decode() for x in keys]
        values = [i, i*13, True, '🕯' if name == 'unicode' else 'ok']
        if name == 'mixed':
            values[1] = [None, [i], {'n': i}, i/8][i%4]
        rows.append(dict(zip(k,values*8)))
    if name == 'unicode':
        return lambda: json.dumps(rows, ensure_ascii=False)
    return lambda: json.dumps(rows)
