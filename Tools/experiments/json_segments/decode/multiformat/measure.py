"""Paired decoder comparisons. Input generation and plan binding are untimed."""
import csv
import io
import json
import os
from pathlib import Path
import subprocess
import sys
from statistics import median
from xml.etree import ElementTree as ET

import bench
import weave

root = Path(__file__).resolve().parent
paths = dict(base=root.parent/'base', shared=root/'shared')


def inputs(n, width):
    rows = [dict(price=300+i, quantity=i%11, **{f'k{j}': i+j for j in range(width-2)})
            for i in range(n)]
    yield 'json', json.dumps(rows)
    stream = io.StringIO(newline='')
    writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
    writer.writeheader()
    writer.writerows(rows)
    yield 'csv', stream.getvalue()
    yield 'xml_attributes', '<root>'+''.join(
        '<row '+' '.join(f'{k}="{v}"' for k,v in row.items())+'/>' for row in rows)+'</root>'
    yield 'xml_children', '<root>'+''.join(
        '<row>'+''.join(f'<{k}>{v}</{k}>' for k,v in row.items())+'</row>' for row in rows)+'</root>'


def baseline(source, text):
    if source == 'json':
        return sum(r['price']*r['quantity'] for r in json.loads(text))
    if source == 'csv':
        return sum(int(r['price'])*int(r['quantity']) for r in
                   csv.DictReader(io.StringIO(text, newline=''), dialect=csv.excel))
    if source == 'xml_attributes':
        return sum(int(r.attrib['price'])*int(r.attrib['quantity'])
                   for r in ET.fromstring(text) if r.tag == 'row')
    return sum(int(r.findtext('price'))*int(r.findtext('quantity'))
               for r in ET.fromstring(text) if r.tag == 'row')


def cases():
    program = weave.compile_sum()
    native = sys.argv[-1] == 'shared'

    def case(label, source, text):
        fn = (weave.bind(program, source, 'price', 'quantity') if native
              else lambda doc: baseline(source, doc))
        return label, lambda: fn(text)

    for n, width in [(1,2),(2048,2),(256,40)]:
        for source, text in inputs(n,width):
            yield case(f'{source}_{n}x{width}', source, text)
            if source == 'csv' and n > 1:
                def indexed(text=text):
                    reader = csv.reader(io.StringIO(text, newline=''))
                    next(reader)
                    return sum(int(r[0])*int(r[1]) for r in reader)
                yield f'indexed_{n}x{width}', (case('', source, text)[1] if native else indexed)
    for label, payload in [('quoted', '"a,b""c\nd"'), ('unicode', '猫')]:
        text = 'price,extra,quantity\n'+f'600,{payload},3\n'*2048
        yield case(label, 'csv', text)
        if label == 'unicode':
            buf = text.encode()
            bound = weave.bind(program, 'csv', 'price', 'quantity') if native else lambda s: baseline('csv', s)
            yield 'unicode_fresh', lambda: bound(buf.decode())
    text = 'price,quantity\n'+'600,3\n'*2048+'9999999999999999999,3\n'
    yield case('overflow', 'csv', text)
    for source, text in inputs(256,40):
        if source in ('csv', 'json'):
            if native:
                f = weave.bind(weave.compile_sum('a*(b-a)'), source, 'price', 'quantity')
            elif source == 'csv':
                def f(t):
                    return sum(int(r['price'])*(int(r['quantity'])-int(r['price']))
                               for r in csv.DictReader(io.StringIO(t, newline='')))
            else:
                def f(t):
                    return sum(r['price']*(r['quantity']-r['price']) for r in json.loads(t))
            yield source+'_compound', lambda f=f,text=text: f(text)
    for source,text in inputs(256,40):
        if source.startswith('xml'):
            def parse(text=text):
                if native:
                    parser = ET.XMLParser(target=NullTarget())
                    return ET.fromstring(text, parser=parser)
                ET.fromstring(text)
            yield source+'_parse_only', parse


class NullTarget:
    def close(self):
        return None


def run(cpu):
    labels = list(paths)
    os.sched_setaffinity(0, {cpu})
    workers = []
    for label in labels:
        path = paths[label]
        env = dict(os.environ, PYTHONPATH=str(path)+os.pathsep+str(root.parent)+os.pathsep+str(root/'shared'))
        workers.append(subprocess.Popen([sys.executable, __file__, 'worker', label],
                       env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True))
    out = csv.writer(sys.stdout, lineterminator='\n').writerow
    out(['case', 'cpu', 'round', 'order'] +
        [label+'_'+k for k in ('ns', 'calls', 'bytes') for label in labels])

    for name, _ in cases():
        info = [p.stdout.readline().split() for p in workers]
        assert all(i[:2] == info[0][:2] and i[0] == name for i in info)
        for j in range(12):
            order = [(j+cpu)%2, (j+cpu+1)%2]
            times = [0]*len(labels)
            for k in order:
                p = workers[k]
                print('go', file=p.stdin, flush=True)
                times[k] = float(p.stdout.readline())
            out([name, cpu, j, ''.join(map(str, order)), *times,
                 *(i[k] for k in (2, 3) for i in info)])
        sys.stdout.flush()
        for p in workers:
            print('next', file=p.stdin, flush=True)
    for p in workers:
        assert p.wait() == 0


def report():
    labels = list(paths)
    groups = {}
    for r in csv.DictReader(sys.stdin):
        groups.setdefault(r['case'], {}).setdefault(r['cpu'], []).append(r)
    out = csv.writer(sys.stdout, lineterminator='\n').writerow
    out('case variant ratio low high ns calls bytes'.split())
    for name, cpus in groups.items():
        assert all(len(g) == 12 for g in cpus.values())
        for label in labels:
            v = [median(float(r[os.getenv('REFERENCE', 'base')+'_ns']) / float(r[label+'_ns']) for r in g)
                 for g in cpus.values()]
            row = [median(median(float(r[label+'_'+k]) for r in g) for g in cpus.values())
                   for k in ('ns', 'calls', 'bytes')]
            out([name, label, *[round(f(v), 4) for f in (median, min, max)], *row])


if __name__ == '__main__':
    if len(sys.argv) == 1:
        report()
    elif sys.argv[1] == 'worker':
        bench.cases = cases
        path = paths[sys.argv[2]]
        bench.root = path.parent
        bench.worker(path.name)
    else:
        run(int(sys.argv[1]))
