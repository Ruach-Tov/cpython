import numpy as np,csv
from gridstats import pairs,cpus
rng=np.random.default_rng(301)
import sys
repeat='--repeat' in sys.argv
prefix='repeat' if repeat else 'follow'
n=161 if repeat else 61
for pair in (['VE'] if repeat else pairs):
    sessions=[]
    for cpu in cpus:
        with open(f'{prefix}-{cpu}.csv') as f:
            rows=[r for r in csv.DictReader(f) if r['pair']==pair]
        assert len(rows)==n
        t=np.array([[float(r[k]) for k in 'abcd'] for r in rows])
        # Percent difference between diagonal and off-diagonal geometric means.
        sessions.append(100*(np.sqrt(t[:,0]*t[:,3]/(t[:,1]*t[:,2]))-1))
    x=np.array(sessions)
    samples=np.stack([rng.choice(t,size=(5000,n)) for t in x])
    b=np.median(np.median(samples,axis=2),axis=0)
    print(pair,*(rows[0][k] for k in ('x0','x1','y0','y1')),
          'per CPU',np.median(x,axis=1).round(2),'median and 95% interval',
          round(float(np.median(np.median(x,axis=1))),2),np.percentile(b,[2.5,97.5]).round(2))
