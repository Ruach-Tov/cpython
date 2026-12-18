"""Run as a main script with Weave off, on and explain. Times exclude setup."""
import csv
import io
import json
from statistics import median
import sys
from timeit import repeat
from xml.etree import ElementTree as ET


def dictionaries(rows):
    return [(r['q'], r['q'] * r['p']) for r in rows if r['q'] >= 16]


def json_rows(doc):
    return [(r['q'], r['q'] * r['p']) for r in json.loads(doc) if r['q'] >= 16]


def csv_rows(doc):
    rows = csv.DictReader(io.StringIO(doc, newline=''))
    return [(int(r['q']), int(r['q']) * int(r['p'])) for r in rows if int(r['q']) >= 16]


def xml_rows(doc):
    rows = ET.fromstring(doc).findall('row')
    return [(int(r.findtext('q')), int(r.findtext('q')) * int(r.findtext('p')))
            for r in rows if int(r.findtext('q')) >= 16]


rows = [dict(q=i % 32, p=i % 101) for i in range(1024)]
expected = [(i % 32, (i % 32) * (i % 101)) for i in range(1024) if i % 32 >= 16]
table = 'q,p\r\n' + ''.join('{q},{p}\r\n'.format(**r) for r in rows)
xml = '<data>' + ''.join('<row><q>{q}</q><p>{p}</p></row>'.format(**r)
                         for r in rows) + '</data>'
for func, data in ((dictionaries, rows), (json_rows, json.dumps(rows)),
                   (csv_rows, table), (xml_rows, xml)):
    if func(data) != expected:
        raise AssertionError(func)
    if sys._xoptions.get('weave') != 'explain':
        seconds = median(repeat(lambda: func(data), number=50, repeat=7))
        print(func.__name__, round(seconds * 1e6 / 50, 2), 'us')
