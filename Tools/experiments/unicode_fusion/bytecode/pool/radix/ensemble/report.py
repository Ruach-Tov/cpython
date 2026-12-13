"""Summarize matched time ratios, giving each CPU and each case one vote."""
import csv
from pathlib import Path
from statistics import median, geometric_mean

root = Path(__file__).resolve().parent
cpus = range(1, 6)


def read(name):
    with (root / (name + '.csv')).open() as f:
        return list(csv.DictReader(f))


def save(name, rows):
    with (root / (name + '.csv')).open('w') as f:
        w = csv.DictWriter(f, rows[0], lineterminator='\n')
        w.writeheader()
        w.writerows(rows)


def compare(name, pairs):
    row = {'case': name}
    for label, vals in zip(('stock', 'indexed'), pairs, strict=True):
        for key, func in [('vs_', median), ('min_', min), ('max_', max)]:
            row[key + label] = round(func(vals), 5)
    return row


memory = {r['case']: r for r in read('memory')}
coverage = {r['case']: r for r in read('coverage')}
assert len(memory) == 30 and memory.keys() == coverage.keys()
raw = [read(f'cpu-{c}') for c in cpus]
ratios = {}
rows = []
for name, record in memory.items():
    blocks = [[r for r in data if r['case'] == name] for data in raw]
    n = int(record['n'])
    assert n == int(coverage[name]['n'])
    for cpu, block in zip(cpus, blocks):
        assert [int(r['round']) for r in block] == list(range(9))
        assert all(int(r['n']) == n and int(r['cpu']) == cpu for r in block)
        for position in range(3):
            assert sorted(r['order'][position] for r in block) == list('iiirrrsss')
    ratios[name] = [[median(float(r[label+'_ns']) / float(r['radix_ns']) for r in block)
                     for block in blocks] for label in ('stock', 'indexed')]
    row = compare(name, ratios[name])
    for label in ('stock', 'indexed', 'radix'):
        row[label+'_ns'] = round(median(median(float(r[label+'_ns']) for r in block)
                                        for block in blocks), 2)
        for stat in ('requests', 'bytes'):
            key = label + '_' + stat
            row[key] = round(int(record[key])/n, 3)
    rows.append(row)
save('summary', rows)

screens = 'tqdm figlet chart braille fire matrix'.split()
validation = 'logging ipython jinja pygments rich'.split()
apps = screens + ['cave_long', 'cave_perfect'] + validation
controls = 'strings one default float'.split()
dev = [x for x in memory if x not in validation + controls]
groups = {'applications': apps, 'other_apps': [x for x in apps if x != 'matrix'],
          'screens': screens, 'holdouts': validation,
          'json': [x for x in memory if x.startswith('json_')],
          'development': dev, 'ensemble': dev + validation, 'extended': list(memory)}
rows = []
for group, names in groups.items():
    result = compare(group, [[geometric_mean(ratios[x][i][cpu] for x in names)
                              for cpu in range(5)] for i in range(2)])
    rows.append(dict(result, count=len(names)))
save('groups', rows)

checks = [read(f'recheck-{c}') + read(f'control-{c}') for c in cpus]
rows = []
for name in screens + validation + ['json_emoji', 'json_empty_list', 'strings']:
    blocks = [[r for r in data if r['case'] == name] for data in checks]
    for cpu, block in zip(cpus, blocks):
        assert [int(r['round']) for r in block] == list(range(9))
        assert all(int(r['cpu']) == cpu and r['n'] == memory[name]['n'] for r in block)
    rows.append(compare(name, [[median(float(r[label+'_ns']) / float(r['radix_ns'])
                                       for r in block) for block in blocks]
                               for label in ('stock', 'indexed')]))
save('recheck', rows)

isolated = [read(f'lexer-{c}') for c in cpus]
for cpu, block in zip(cpus, isolated):
    assert [int(r['round']) for r in block] == list(range(9))
    assert all(r['case'] == 'pygments' and int(r['cpu']) == cpu for r in block)
save('lexer', [compare('pygments', [
    [median(float(r[label+'_ns']) / float(r['radix_ns']) for r in block)
     for block in isolated] for label in ('stock', 'indexed')])])
