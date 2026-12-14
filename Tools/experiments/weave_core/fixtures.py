"""Deterministic workloads and independent standard-library consumers."""
from array import array
import csv
import io
import json
from xml.etree import ElementTree as ET


def documents(rows):
    buf = io.StringIO(newline='')
    keys = ['price', 'quantity', 'note']
    writer = csv.DictWriter(buf, keys)
    writer.writeheader()
    writer.writerows(rows)
    xml = '<data>' + ''.join(
        f'<row><price>{r["price"]}</price><note>skip</note>'
        f'<quantity>{r["quantity"]}</quantity></row>' for r in rows) + '</data>'
    return dict(dict=rows, json=json.dumps(rows), csv=buf.getvalue(), xml=xml)


def fixture(n):
    return documents([dict(quantity=i%19+1, price=i*7-250, note='skip')
                      for i in range(n)])


def ordinary(src, dest, data):
    if src == 'dict':
        values = (r['quantity']*r['price'] for r in data)
    elif src == 'json':
        values = (r['quantity']*r['price'] for r in json.loads(data))
    elif src == 'csv':
        rows = csv.DictReader(io.StringIO(data, newline=''))
        values = (int(r['quantity'])*int(r['price']) for r in rows)
    else:
        rows = ET.fromstring(data).findall('row')
        values = (int(r.findtext('quantity'))*int(r.findtext('price')) for r in rows)
    return render(dest, values)


def render(dest, values, label='total'):
    if dest == 'sum':
        return sum(values)
    if dest == 'array':
        return memoryview(array('d', values))
    if dest == 'json':
        return json.dumps([{label: x} for x in values])
    buf = io.StringIO(newline='')
    w = csv.writer(buf)
    w.writerow([label])
    w.writerows((x,) for x in values)
    return buf.getvalue()
