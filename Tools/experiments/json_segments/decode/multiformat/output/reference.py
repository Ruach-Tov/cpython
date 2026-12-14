"""Independent ordinary Python transforms, also usable under python3 -I."""
import csv
import io
import json
import random

labels = ('id', 'category', 'net', 'units', 'label', 'net_copy')


def encode(rows, keys, dest):
    if dest == 'json':
        return json.dumps(rows)
    buf = io.StringIO(newline='')
    w = csv.writer(buf)
    w.writerow(keys)
    w.writerows([r[k] for k in keys] for r in rows)
    return buf.getvalue()


def ordinary(doc, source, dest):
    rows = (json.loads(doc) if source == 'json' else
            csv.DictReader(io.StringIO(doc, newline='')))

    def features():
        for r in rows:
            if int(r['active']) and not int(r['hold']):
                units = int(r['units'])
                net = units * int(r['price']) - int(r['discount'])
                yield r['id'], r['category'], net, units, int(r['target']), net

    if dest == 'json':
        return json.dumps([dict(zip(labels, values)) for values in features()])
    buf = io.StringIO(newline='')
    w = csv.writer(buf)
    w.writerow(labels)
    w.writerows(features())
    return buf.getvalue()


def corpus():
    rng = random.Random(1754)
    chars = ['a', '1', ' ', ',', '"', '\r', '\n', '\t', '\x00', '\x7f', '😊', 'é', '漢']
    keys = ['id', 'category', 'units', 'price', 'discount', 'target', 'active', 'hold']
    for i in range(400):
        rng.shuffle(keys)
        rows = []
        for _ in range(rng.randrange(10)):
            r = {k:rng.randrange(-1000, 1000) for k in keys}
            for k in ('id', 'category'):
                r[k] = ''.join(rng.choices(chars, k=rng.randrange(20)))
            r.update(active=rng.choice([0, 1, 1]), hold=rng.choice([0, 0, 1]))
            rows.append(r)
        for src in ('csv', 'json'):
            doc = encode(rows, keys, src)
            for dst in ('csv', 'json'):
                print(json.dumps([src, dst, doc, ordinary(doc, src, dst)]))


def positional_export(doc):
    reader = csv.reader(io.StringIO(doc, newline=''))
    header = next(reader)
    active, hold, uid, category, units, price, discount, target = map(
        header.index, ('active','hold','id','category','units','price','discount','target'))
    out = io.StringIO(newline='')
    write = csv.writer(out).writerow
    write(labels)
    for row in reader:
        if int(row[active]) and not int(row[hold]):
            qty = int(row[units])
            net = qty * int(row[price]) - int(row[discount])
            write((row[uid], row[category], net, qty, int(row[target]), net))
    return out.getvalue()


if __name__ == '__main__':
    corpus()
