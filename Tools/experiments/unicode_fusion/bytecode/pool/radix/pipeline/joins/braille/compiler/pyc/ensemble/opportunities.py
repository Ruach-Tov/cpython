"""Count candidate operations in the unmodified suite outside timing."""
from collections import Counter
import csv
import sys
import os
from run import radix,here

sys.path[:0]=[str(here.parent),str(here.parents[1]),str(radix.parents[1])]
from weave_cache import enable
enable(*os.environ['PYTHONPATH'].split(os.pathsep)[:-1])
from measure import digest
from ensemble import holdouts
from screen_probe import workloads
from markupsafe import _escape_inner
from pygments.formatters.terminal import TerminalFormatter
from rich.control import strip_control_codes
from pyfiglet import FigletBuilder

def observe(frame,event,arg):
    code=frame.f_code
    if event=='call' and code is strip_control_codes.__code__:
        text=frame.f_locals['text']
        table=frame.f_locals['_translate_table']
        counts['control translation calls']+=1
        if type(text) is str and type(table) is dict and all(ord(ch) not in table for ch in text):
            counts['exact str unchanged by table']+=1
            counts['unchanged characters']+=len(text)
    elif event=='call' and code is _escape_inner.__code__:
        value=frame.f_locals['s']
        counts['escape calls']+=1
        if type(value) is str and not any(c in value for c in '&><\'"'):
            counts['exact str no HTML specials']+=1
    elif event=='c_call' and code is TerminalFormatter.format_unencoded.__code__:
        if arg.__name__=='splitlines':
            s=arg.__self__
            counts['splitlines calls']+=1
            if type(s) is str and s and not any(c in s for c in '\r\n\v\f\x1c\x1d\x1e\x85\u2028\u2029'):
                counts['nonempty exact str without line breaks']+=1
        elif arg.__name__=='rstrip':
            counts['rstrip calls']+=1
    elif event=='c_call' and code is FigletBuilder.smushAmount.__code__:
        if arg.__name__ in ('lstrip','rstrip'):
            s=arg.__self__
            counts['trim calls']+=1
            if type(s) is str and (s.startswith(' ') if arg.__name__=='lstrip' else s.endswith(' ')):
                counts['trims changing length']+=1

expected={}
for path in (radix.parent/'raw/coverage.csv',radix.parents[2]/'data_ensemble/holdout-life.csv'):
    with path.open() as f:
        for r in csv.DictReader(f):
            expected[r['case']]=r['sha256']
out=csv.writer(sys.stdout,lineterminator='\n').writerow
out(['case','metric','total','per_output'])
for name,n,fn in [*[(k,n,f) for k,n,f in workloads() if k=='figlet'],*holdouts()]:
    if name not in ('figlet','jinja','pygments','rich'):
        continue
    if name=='figlet':
        for _ in range(32):
            fn(0)
    counts=Counter()
    sys.setprofile(observe)
    try:
        data=[fn(i) for i in range(n)]
    finally:
        sys.setprofile(None)
    if name=='figlet':
        data=[x.encode() for x in data]
    assert digest(data)==expected[name]
    for k,v in counts.items():
        out([name,k,v,v/n])
