"""Inspect values separately from timing. No replacements inside the apps."""
from collections import Counter
import csv
import sys
from profile_apps import cases

write = csv.writer(sys.stdout, lineterminator='\n').writerow
write(['case','metric','total','per_output'])
for case,n,batch,digest in cases():
    counts = Counter()
    early = Counter()
    def observe(frame, event, value):
        code = frame.f_code
        name = code.co_name
        if case == 'schedule' and event == 'call' and 'tabulate' in code.co_filename:
            if name == '_to_str':
                s = frame.f_locals['s']
                counts['preflight '+type(s).__name__] += 1
                if type(s) is float:
                    early[id(s)] += 1
            elif name == '_format':
                v = frame.f_locals['val']
                if type(v) is float and early[id(v)]:
                    early[id(v)] -= 1
                    counts['same float presented again'] += 1
            elif name in ('_padleft','_padright'):
                counts[name+' width '+str(frame.f_locals['width'])] += 1
        elif case == 'chart' and event == 'c_call' and name == 'plot' and getattr(value,'__name__','') == 'rstrip':
            row = value.__self__
            counts['rows'] += 1
            counts['characters before trim'] += len(row)
            counts['characters trimmed'] += len(row)-len(row.rstrip())
        elif case == 'braille' and event == 'return' and name == 'color' and code.co_filename.endswith('_colors.py'):
            counts['color calls'] += 1
            counts['no foreground or background'] += frame.f_locals['fg'] is None and frame.f_locals['bg'] is None
            counts['identity return'] += value is frame.f_locals['text']
            counts['blank braille'] += value == chr(0x2800)
    original = digest(batch())
    sys.setprofile(observe)
    try:
        data = batch()
    finally:
        sys.setprofile(None)
    assert digest(data)==original
    for k,v in sorted(counts.items()):
        write([case,k,v,v/n])
