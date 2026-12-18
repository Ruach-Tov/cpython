"""Comparable CSV, JSON and XML inputs. Run this file as the main script."""
import csv
import html
import io
import json
import sys
from statistics import median
from timeit import repeat
from xml.etree import ElementTree as ET


def csv_page(doc):
    rows = csv.DictReader(io.StringIO(doc, newline=''))
    return ('<ul>' + '\n'.join(
        f'<li>{html.escape(r["name"])}: {int(r["q"])*int(r["price"])}</li>'
        for r in rows if int(r['q']) >= 16) + '</ul>').encode()


def json_page(doc):
    rows = json.loads(doc)
    return ('<ul>' + '\n'.join(
        f'<li>{html.escape(r["name"])}: {r["q"]*r["price"]}</li>'
        for r in rows if r['q'] >= 16) + '</ul>').encode()


def xml_page(doc):
    rows = ET.fromstring(doc).findall('row')
    return ('<ul>' + '\n'.join(
        f'<li>{html.escape(r.findtext("name"))}: {int(r.attrib["q"])*int(r.findtext("price"))}</li>'
        for r in rows if int(r.attrib['q']) >= 16) + '</ul>').encode()


def json_text(doc):
    return '|'.join(f'{html.escape(r["name"], quote=False)}' for r in json.loads(doc))


def xml_text(doc):
    return '|'.join(f'{html.escape(r.attrib["name"], quote=False)}'
                    for r in ET.fromstring(doc).findall('row'))


def documents(rows, ascii_only=False):
    buf = io.StringIO(newline='')
    writer = csv.DictWriter(buf, fieldnames=['q', 'name', 'price'])
    writer.writeheader()
    writer.writerows(rows)
    xml = '<data>' + ''.join(
        f'<row q="{r["q"]}" name="{html.escape(r["name"])}">'
        f'<name>{html.escape(r["name"])}</name><price>{r["price"]}</price></row>'
        for r in rows) + '</data>'
    return buf.getvalue(), json.dumps(rows, ensure_ascii=ascii_only), xml


if __name__ == '__main__':
    for case, name in [('plain', 'wheat'), ('mixed', '🌾 café & <grain>')]:
        rows = [dict(q=i % 32, price=i % 101, name=name) for i in range(1024)]
        docs = documents(rows)
        expected = ('<ul>' + '\n'.join(
            f'<li>{html.escape(name)}: {r["q"]*r["price"]}</li>'
            for r in rows if r['q'] >= 16) + '</ul>').encode()
        for fn, doc in zip((csv_page, json_page, xml_page), docs):
            if fn(doc) != expected:
                raise AssertionError((case, fn))
            if sys._xoptions.get('weave') != 'explain':
                times = repeat(lambda: fn(doc), number=20, repeat=7)
                print(case, fn.__name__, round(median(times)*1e6/20, 2))
