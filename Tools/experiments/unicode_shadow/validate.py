"""Small exact graphs, including retention, sharing and address reuse."""
import sys,os,tempfile
from pathlib import Path
def capture(fn):
    with tempfile.TemporaryDirectory() as d:
        report=Path(d)/'window'
        edges=Path(d)/'edges'
        os.environ['STR_REPORT']=str(report)
        os.environ['STR_EDGES']=str(edges)
        probe=sys._str_life
        probe(True)
        fn()
        n,b,lost,rows=probe(False)
        del os.environ['STR_REPORT'],os.environ['STR_EDGES']
        assert lost==0 and sum(r[5] for r in rows)==n
        data=report.read_text().splitlines()
        counters=list(map(int,data[0].split(',')[1:]))
        assert counters[:3]==[n,b,0]
        return counters,data,edges.read_text().splitlines()
def pin(materialize=True,keep=True):
    a='x'*int(65536)
    if materialize: hash(a)
    b=a[5:9]
    c=a[7:11]
    d=b+c
    del b,c
    if not keep: hash(d)
    del a
    assert len(d)==8
for materialize,keep in [(True,True),(True,False),(False,True)]:
    c,rows,edges=capture(lambda:pin(materialize,keep))
    assert c[-1]==(65536 if materialize and keep else 0),(c,rows)
    assert c[3]==4
    assert sum(x.startswith('N,') for x in edges)==4
    assert sum(x.endswith(',slice') for x in edges)==2
def wide():
    a='🐈'*int(250)
    b=''.join([a,a])
    b.encode()
c,rows,edges=capture(wide)
assert c[3]==2 and c[-1]==0
assert any(r.startswith('B,3,4,1,-,1,1000,250,') for r in rows),rows
assert any(r.startswith('B,2,4,2,') and ',1,2000,500,' in r for r in rows),rows
def reuse():
    for i in range(5000):
        s='A'*int(10)
        hash(s)
c,rows,edges=capture(reuse)
assert len({row.split(',')[1] for row in edges if row.startswith('N,')})==5000
print('5 shadow controls passed')

