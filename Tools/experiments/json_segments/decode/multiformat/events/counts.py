"""Run with the instrumented parser only."""
import csv
import sys
from xml.etree import ElementTree as ET

import bench_events
import measure
import weave

out = csv.writer(sys.stdout, lineterminator='\n').writerow
out('shape mode native_starts native_ends dictionaries python_calls'.split())
for shape, kind, text in bench_events.cases():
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
            p._select_events(weave.native._EVENTS_V1)
        else:
            p._select_start_names(('row', 'price', 'quantity') if children else ('row',))
        assert ET.fromstring(text, parser=p) == expected
        counts = p._event_counts()
        starts = sum(1 for _ in ET.fromstring(text).iter())
        expected_counts = ((starts, starts, 0, 0) if mode == 'direct'
                           else (0, 0, starts, 2*starts))
        assert counts == expected_counts, (counts, expected_counts)
        out([shape, mode, *counts])
