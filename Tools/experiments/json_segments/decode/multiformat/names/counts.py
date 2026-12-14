"""Run with the instrumented parser only."""
import csv
import sys
from xml.etree import ElementTree as ET

import bench_names
import measure
import weave

out = csv.writer(sys.stdout, lineterminator='\n').writerow
out('shape mode lookups cache_hits matched ignored'.split())
for shape, kind, text in bench_names.cases():
    children = kind == 'xml_children'
    expected = measure.baseline(kind, text)
    for mode in ('prior', 'direct'):
        target = weave.native.xml_target('row', 'price', 'quantity',
                                         weave.compile_sum(), children)
        p = ET.XMLParser(target=target)
        p._omit_end_names()
        p._select_attributes(() if children else ('price', 'quantity'))
        p._select_text(weave.native._TEXT_V1, True)
        if mode == 'direct':
            p._select_start_names(('row', 'price', 'quantity') if children else ('row',))
        assert ET.fromstring(text, parser=p) == expected
        counts = p._name_counts()
        if mode == 'prior':
            starts = counts[0]
        else:
            assert counts[0] == 0 and sum(counts[2:]) == starts
        out([shape, mode, *counts])
