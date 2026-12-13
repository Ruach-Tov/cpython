"""Control for repeated references, string width and payload length."""
from pathlib import Path
import csv,gc,os,pprint,sys,tempfile
from summarise import read,metrics
import summarise
from collections import Counter
summarise.flows=Counter()
summarise.detail=Counter()
w=csv.writer(sys.stdout,lineterminator='\n')
w.writerow(['shape','length','char','output_bytes',*metrics])
with tempfile.TemporaryDirectory() as tmp:
    path=Path(tmp)/'trace'
    os.environ['STR_REPORT']=str(path)
    for length in (16,128,2048):
        for char in ('a','🐈'):
            for shape in ('shared','distinct'):
                def record(i):
                    return ('row',i,('a'*(length-1)+char),{'value':i})
                rows=[record(1234)]*1000 if shape=='shared' else [record(i) for i in range(1000,2000)]
                def work():
                    return pprint.pformat(rows).encode()
                expected=work()
                gc.collect()
                probe=sys._str_life
                probe(True)
                got=work()
                n,b,lost,totals=probe(False)
                assert got==expected and not lost and sum(r[5] for r in totals)==n
                c=read(path)
                w.writerow([shape,length,char,len(got),*[c[k] for k in metrics]])
