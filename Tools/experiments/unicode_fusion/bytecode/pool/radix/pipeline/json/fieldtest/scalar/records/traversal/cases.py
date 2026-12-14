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

base = make
def make(name):
    if name not in ('split','splitlate','holes','shifted','general','slot63','slot64'):
        return base(name)
    class Row:
        pass
    rows = []
    owners = []
    for i in range(64):
        if name.startswith('split'):
            obj = Row()
            owners.append(obj)
            obj.a, obj.b, obj.c = i, i+1, i+2
            if name == 'splitlate' and i == 63:
                del obj.a
                obj.a = i
            row = vars(obj)
        else:
            holes = {'slot63':61, 'slot64':62, 'general':0}.get(name, 1)
            if name == 'shifted' and i == 63:
                holes = 0
            row = {'pad%d'%j:0 for j in range(holes)}
            if name == 'general':
                row[42] = None
            row.update(a=i,b=i+1,c=i+2)
            for j in range(holes):
                del row['pad%d'%j]
            if name == 'general':
                del row[42]
        rows.append(row)
    return lambda keep=owners: json.dumps(rows)
