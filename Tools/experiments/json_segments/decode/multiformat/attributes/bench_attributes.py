"""Measure the marginal effect of projecting XML attributes with the same parser."""
import csv
import os
from pathlib import Path
import random
from statistics import median
import sys
from time import process_time_ns
from xml.etree import ElementTree as ET

import _elementtree
import _requests
import measure
import weave


def cases():
    for width in (2, 4, 8, 16, 40, 80):
        for kind,text in measure.inputs(2048 if width == 2 else 256,width):
            if kind == 'xml_attributes' or (kind == 'xml_children' and width == 40):
                yield kind[4:]+'_'+str(width),kind,text
    extra = ''.join(f' ignored{i}="value{i}"' for i in range(38))
    yield 'child_extras','xml_children','<root>'+(
        f'<row{extra}><price>300</price><quantity>2</quantity></row>'*256)+'</root>'
    yield 'last','xml_attributes','<root>'+(
        f'<row{extra} quantity="2" price="300"/>'*256)+'</root>'


def run(seed):
    assert Path(_elementtree.__file__).resolve().parent == Path('opt').resolve()
    assert Path(weave.native.__file__).resolve().parent == Path('opt').resolve()
    code = weave.compile_sum()
    out = csv.writer(sys.stdout,lineterminator='\n').writerow
    out('shape cpu round variant ns calls bytes'.split())
    for cpu in range(1,6):
        os.sched_setaffinity(0, {cpu})
        rng = random.Random(cpu+seed)
        for shape,kind,text in cases():
            children = kind == 'xml_children'

            def target(select):
                def parse():
                    obj = weave.native.xml_target('row','price','quantity',code,children)
                    parser = ET.XMLParser(target=obj)
                    parser._omit_end_names()
                    if select:
                        parser._select_attributes(() if children else ('price','quantity'))
                    return ET.fromstring(text,parser=parser)
                return parse

            jobs = dict(tree=lambda: measure.baseline(kind,text),
                        depth=target(False),selected=target(True))
            expected = jobs['tree']()
            assert weave.bind(code,kind,'price','quantity')(text) == expected
            info = {}
            for key,fn in jobs.items():
                fn()
                result,calls,size = _requests.measure(fn)
                assert result == expected
                info[key] = calls,size
            for j in range(16):
                for key in rng.sample(list(jobs),len(jobs)):
                    fn = jobs[key]
                    t = process_time_ns()
                    fn()
                    fn()
                    out([shape,cpu,j,key,(process_time_ns()-t)/2,*info[key]])
            sys.stdout.flush()


def report():
    groups = {}
    for r in csv.DictReader(sys.stdin):
        groups.setdefault(r['shape'],{}).setdefault(r['variant'],{}).setdefault(
            r['cpu'],[]).append(r)
    out = csv.writer(sys.stdout,lineterminator='\n').writerow
    refs = ('tree','depth')
    out(['shape','variant','us','calls','bytes'] +
        [f'{ref}_{field}' for ref in refs for field in ('ratio','low','high')])
    for shape,variants in groups.items():
        for v,cpus in variants.items():
            assert len(cpus)==5 and all(len(g)==16 for g in cpus.values())
            row = [median(median(float(r[k]) for r in g) for g in cpus.values())
                   for k in ('ns','calls','bytes')]
            row[0] /= 1000
            for ref in refs:
                ratios = [median(float(a['ns'])/float(b['ns']) for a,b in zip(
                    variants[ref][cpu],rows)) for cpu,rows in cpus.items()]
                row.extend([median(ratios),min(ratios),max(ratios)])
            out([shape,v,*[round(x,4) for x in row]])


if __name__ == '__main__':
    report() if len(sys.argv)==1 else run(int(sys.argv[1]))
