"""Check output invariants and retain paired measurements without repeated digests."""
import csv
from pathlib import Path
from subprocess import check_output
import sys

audit={r['case']:r for r in csv.DictReader(open('audit.csv'))}
def summarize(paths):
    return check_output([sys.executable,'summary.py',*paths],text=True)
allpaths=[]
for phase in ('final','repeat'):
    paths=[g+phase+'.csv' for g in ('reg','hold')]
    allpaths+=paths
    Path(phase+'-summary.csv').write_text(summarize(paths))
    for path in paths:
        rows=list(csv.DictReader(open(path)))
        assert len(rows)==(9 if path.startswith('reg') else 7)*96
        with open('pairs-'+path,'w') as stream:
            w=csv.writer(stream,lineterminator='\n').writerow
            cols='group case cpu round loops stock woven opt auto'.split()
            w(cols)
            for r in rows:
                ref=audit[r['case']]
                assert ref['hash']==r['hash']
                assert ref['guard_pass']==r['guard_pass']
                w([r[c] for c in cols])
Path('combined.csv').write_text(summarize(allpaths))
with open('coverage.csv','w') as stream:
    w=csv.writer(stream,lineterminator='\n').writerow
    cols='group case dumps iter guard_pass build math'.split()
    w([*cols,'fallback','constructors','hash'])
    seen=set()
    for path in allpaths[:2]:
        for r in csv.DictReader(open(path)):
            if r['case'] not in seen:
                seen.add(r['case'])
                ref=audit[r['case']]
                w([*[r[c] for c in cols],ref['fallback'],ref['constructors'],r['hash']])
assert len(seen)==16
