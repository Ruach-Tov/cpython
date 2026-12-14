"""Exercise physical slot guards independently of the timing fixtures."""
import hashlib, json, random
rng = random.Random(352)
h = hashlib.sha256()
count = 0
for i in range(600):
    class Instance:
        pass
    keys = ['field%d' % j for j in range(rng.randrange(2, 23))]
    rng.shuffle(keys)
    owners, rows = [], []
    # Seed shared keys in a different order from the records.
    seed = Instance()
    for key in reversed(keys):
        setattr(seed, key, 17)
    gap = rng.randrange(0, 70)
    for j in range(12):
        if i%2:
            obj = Instance()
            owners.append(obj)
            row = vars(obj)
        else:
            row = {'old%d' % x: 1 for x in range(gap)}
        for k, key in enumerate(keys):
            row[key] = [i,j,k,'⛵'] if k%3 == 0 else j*100+k
        if not i%2:
            for x in range(gap):
                del row['old%d'%x]
        if j == 8:
            if i%6 < 2:
                key = rng.choice(keys)
                row[key] = row.pop(key)
            elif i%6 < 4:
                row = dict(row)
            else:
                del row[keys[-1]]
                row['replacement'] = 'different'
        rows.append(row)
    for opts in ({}, {'ensure_ascii':False}, {'separators':('', '::')},
                 {'sort_keys':True}):
        for value in (rows, [rows, tuple(rows), rows]):
            h.update(json.dumps(value, **opts).encode())
            count += 1
        rows[0][keys[0]] = rng.randrange(10000)
print(count, h.hexdigest())
