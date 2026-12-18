"""Warm filtered CSV rendering. Run as a main script in each Weave mode."""
import csv
import html
import io
from statistics import median
import sys
from timeit import repeat
import tracemalloc


def page(doc):
    rows = csv.DictReader(io.StringIO(doc, newline=''))
    return ('<table>' + '\n'.join(
        f'<tr><td>{html.escape(r["name"])}</td><td>{int(r["qty"]) * int(r["price"])}</td></tr>'
        for r in rows if int(r['qty']) >= 16
    ) + '</table>').encode('utf-8')


def fragment(doc):
    return '|'.join([f'[{html.escape(r["name"], quote=False)}]'
                     for r in csv.DictReader(io.StringIO(doc, newline=''))])


def fixture(name):
    stream = io.StringIO(newline='')
    writer = csv.writer(stream)
    writer.writerow(['name', 'qty', 'price'])
    expected = []
    for i in range(1024):
        qty, price = i % 32, i % 101
        writer.writerow([name, qty, price])
        if qty >= 16:
            expected.append(f'<tr><td>{html.escape(name)}</td><td>{qty*price}</td></tr>')
    return stream.getvalue(), ('<table>' + '\n'.join(expected) + '</table>').encode()


if __name__ == '__main__':
    for label, name in [('plain', 'winter wheat'), ('escaped', 'A&B <"farm">'), ('mixed', "🌾 米 & café's")]:
        doc, expected = fixture(name)
        if page(doc) != expected:
            raise AssertionError(label)
        if sys._xoptions.get('weave') == 'explain':
            continue
        timing = median(repeat(lambda: page(doc), repeat=7, number=30))
        tracemalloc.start()
        value = page(doc)
        _, peak = tracemalloc.get_traced_memory()
        tracemalloc.stop()
        # The same document may already own a UTF-8 cache. Isolate a new
        # input without charging fixture generation to either reader.
        fresh, _ = fixture(name)
        tracemalloc.start()
        first = page(fresh)
        _, fresh_peak = tracemalloc.get_traced_memory()
        tracemalloc.stop()
        if first != expected:
            raise AssertionError(label)
        print(label, round(timing * 1e6 / 30, 2), peak, len(value), fresh_peak)
