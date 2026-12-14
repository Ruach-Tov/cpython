from projection import compile_source

SOURCE = '''def invoice(rows):
    return json.dumps([{"sku": r["sku"], "total": r["qty"] * r["price"]}
                       for r in rows])
'''


def workload(name):
    size = int(name[4:]) if name.startswith('rows') else 256
    source = SOURCE
    if name == 'formula':
        source = source.replace('r["qty"] * r["price"]',
                                '(r["price"] - r["qty"]) * r["qty"] + r["price"]')
    if name == 'custom':
        source = source.replace('rows])', 'rows], sort_keys=True)')
    rows = []
    class Item:
        pass
    keep = []
    for i in range(size):
        sku = f'P-{i:05d}'
        if name == 'escaped':
            sku += '"\n🕯️'
        if name == 'numeric':
            sku = i
        d = dict(sku=sku, qty=i%23+1, price=501+i)
        if name == 'wide':
            d = {**{f'ignored{j}': j for j in range(37)}, **d}
        if name == 'shuffle' and i%2:
            d = dict(reversed(d.items()))
        if name == 'split':
            obj = Item()
            obj.sku, obj.qty, obj.price = d.values()
            keep.append(obj)
            d = vars(obj)
        if name == 'overflow' and i == size-1:
            d['price'] = 2**62
            d['qty'] = 4
        rows.append(d)
    return source, rows, keep


def make(name):
    source, rows, owners = workload(name)
    fn, original, plan = compile_source(source)
    return lambda keep=owners: fn(rows)
