"""Interleave single-stage controls and complete paths in one pinned process."""
import csv
from importlib import util
import os
import random
from statistics import median
import sys
from time import process_time_ns
from xml.etree import ElementTree as ET

import _requests
import measure
import weave


def extension(label):
    spec = util.spec_from_file_location(label+'._weave_formats', label+'/_weave_formats.so')
    mod = util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def run(confirm=False):
    variants = {k: extension(k) for k in
                'empty start end data events unpack no_math fast'.split()}
    variants['tag'] = weave.native
    code = weave.compile_sum()
    out = csv.writer(sys.stdout, lineterminator='\n').writerow
    out('shape cpu round variant ns calls bytes'.split())
    for cpu in range(1,6):
        os.sched_setaffinity(0,{cpu})
        rng = random.Random(321+cpu)
        for n, width in [(256,40),(2048,2)]:
            for kind, text in measure.inputs(n,width):
                if not kind.startswith('xml'):
                    continue
                children = kind == 'xml_children'
                name = kind[4:]+'_'+str(width)
                def target(mod):
                    def parse():
                        obj = mod.xml_target('row','price','quantity',code,children)
                        return ET.fromstring(text,parser=ET.XMLParser(target=obj))
                    return parse
                jobs = {k:target(v) for k,v in variants.items()}
                jobs['tree'] = lambda: measure.baseline(kind,text)
                if confirm:
                    jobs = {k: jobs[k] for k in ('tree', 'tag', 'fast')}
                expected = jobs['tree']()
                info = {}
                for key, fn in jobs.items():
                    fn()
                    result,calls,size = _requests.measure(fn)
                    assert result == (expected if key in ('tree','tag','fast') else 0)
                    info[key] = calls,size
                for j in range(24 if confirm else 12):
                    for key in rng.sample(list(jobs), len(jobs)):
                        fn = jobs[key]
                        t = process_time_ns()
                        fn()
                        fn()
                        elapsed = (process_time_ns()-t)/2
                        out([name,cpu,j,key,elapsed,*info[key]])
                sys.stdout.flush()


def report():
    groups = {}
    for r in csv.DictReader(sys.stdin):
        groups.setdefault(r['shape'],{}).setdefault(r['variant'],{}).setdefault(
            r['cpu'],[]).append(r)
    out = csv.writer(sys.stdout,lineterminator='\n').writerow
    out('shape variant us calls bytes tree_ratio tree_low tree_high tag_ratio tag_low tag_high'.split())
    for shape, variants in groups.items():
        for v, cpus in variants.items():
            assert len(cpus)==5 and all(len(rows) in (12,24) for rows in cpus.values())
            row = [median(median(float(r[k]) for r in rows) for rows in cpus.values())
                   for k in ('ns','calls','bytes')]
            row[0] /= 1000
            for ref in ('tree','tag'):
                ratios = [median(float(a['ns'])/float(b['ns']) for a,b in zip(
                    variants[ref][cpu],rows)) for cpu,rows in cpus.items()]
                row.extend([median(ratios),min(ratios),max(ratios)])
            out([shape,v,*[round(x,4) for x in row]])


if __name__ == '__main__':
    report() if 'report' in sys.argv else run('confirm' in sys.argv)
