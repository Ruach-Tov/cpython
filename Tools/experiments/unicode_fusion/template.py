"""Replay the final HTML5 template stage on actual Docutils visitor data."""
import csv, gc, os, sys, time, tracemalloc
from pathlib import Path
import docutils
from docutils import core
from docutils.writers.html5_polyglot import Writer
from docutils.utils.math.math2html import Trace
Trace.show = lambda *args: None
docs = Path(sys.argv[1])
saved = []
class Capture(Writer):
    def apply_template(self):
        template = Path(self.document.settings.template).read_text(encoding='utf8')
        saved.append((self, template))
        return super().apply_template()

class Fields(dict):
    def __init__(self, writer):
        self.writer = writer
        super().__init__(encoding=writer.document.settings.output_encoding,
                         version=docutils.__version__)

    def __missing__(self, name):
        if name not in self.writer.visitor_attributes:
            raise KeyError(name)
        text = ''.join(getattr(self.writer, name)).rstrip('\n')
        self[name] = text
        return text

def stock(w, t):
    return t % w.interpolation_dict()

def lazy(w, t):
    return t % Fields(w)

# Keep parser and file I/O outside the measured window.
for path in sorted(docs.rglob('*.txt')):
    try:
        core.publish_string(source=path.read_text(encoding='utf-8'), writer=Capture(),
                            settings_overrides={'output_encoding':'unicode',
                                                'input_encoding':'unicode','report_level':5})
    except docutils.ApplicationError:
        continue
assert saved
for w,t in saved:
    assert stock(w,t) == lazy(w,t)
    assert stock(w,'%(body)s%(body)s') == lazy(w,'%(body)s%(body)s')
def replay(fn):
    for w,t in saved:
        fn(w,t)
out = csv.writer(sys.stdout, lineterminator='\n')
out.writerow(['documents','round','mode','ns','peak'])
peak = {}
for fn in (stock,lazy):
    gc.collect()
    tracemalloc.start()
    replay(fn)
    peak[fn] = tracemalloc.get_traced_memory()[1]
    tracemalloc.stop()
for i in range(12):
    for fn in ((stock,lazy) if i%2 else (lazy,stock)):
        start=time.perf_counter_ns()
        for _ in range(10):
            replay(fn)
        out.writerow([len(saved),i,fn.__name__,(time.perf_counter_ns()-start)//10,peak[fn]])
