"""Measure the marginal effect of omitting end names with the same parser."""
from importlib import util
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


def tagged():
    spec = util.spec_from_file_location('old._weave_formats','../shared/_weave_formats.so')
    mod = util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def run(seed):
    old = tagged()
    assert Path(_elementtree.__file__).resolve().parent == Path('opt').resolve()
    assert Path(weave.native.__file__).resolve().parent == Path('opt').resolve()
    code = weave.compile_sum()
    out = csv.writer(sys.stdout,lineterminator='\n').writerow
    out('shape cpu round variant ns calls bytes'.split())
    for cpu in range(1,6):
        os.sched_setaffinity(0, {cpu})
        rng = random.Random(cpu+seed)
        for n, width in [(256,40),(2048,2)]:
            for kind,text in measure.inputs(n,width):
                if not kind.startswith('xml'):
                    continue
                children = kind == 'xml_children'
                shape = kind[4:]+'_'+str(width)

                def target(mod, omit):
                    def parse():
                        obj = mod.xml_target('row','price','quantity',code,children)
                        parser = ET.XMLParser(target=obj)
                        if omit:
                            parser._omit_end_names()
                        return ET.fromstring(text,parser=parser)
                    return parse

                jobs = dict(tree=lambda: measure.baseline(kind,text),
                            original=target(old,False),
                            fast=target(weave.native,False),
                            depth=target(weave.native,True))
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
    refs = ('tree','original','fast')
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
