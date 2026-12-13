"""Summarize the separate diagnostic executable's stderr."""
import csv
import re
import sys

out = csv.writer(sys.stdout, lineterminator='\n')
out.writerow(['case', 'number_hits', 'number_misses', 'render_hits', 'render_misses'])
records = re.findall(r'BEGIN (\w+)\n([NnRr]*)END', sys.stdin.read())
if len(records) != 15:
    raise ValueError('incomplete diagnostic pass')
for name, events in records:
    out.writerow([name, *[events.count(k) for k in 'NnRr']])
