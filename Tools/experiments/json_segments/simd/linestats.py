"""Robust per-offset profiles and permutation controls for placement sweeps."""
import numpy as np,csv,sys
rng=np.random.default_rng(971)
profiles=[]
labels=[]
for path in sys.argv[1:]:
    t=np.full((41,128),np.nan)
    with open(path) as f:
        for r in csv.DictReader(f):
            t[int(r['block']),int(r['line'])]=float(r['ns'])
    assert np.isfinite(t).all()
    labels.append('cpu'+r['cpu']+'rep'+r['rep'])
    profiles.append(np.median(100*(t/np.median(t,axis=1,keepdims=True)-1),axis=0))
p=np.array(profiles)
avg=np.median(p,axis=0)
def rank(v):return np.argsort(np.argsort(v))
def rho(a,b):return np.corrcoef(rank(a),rank(b))[0,1]
def strength(x):
    y=x-x.mean(axis=-1,keepdims=True)
    return abs(np.fft.rfft(y,axis=-1)[...,1:])**2/(y*y).sum(axis=-1,keepdims=True)
for label,x in zip(labels+['median'],[*p,avg]):
    print(label,'rho64 %.3f 0->42 %.2f%% p10,p90'%(
        rho(x[:64],x[64:]),100*((100+x[42])/(100+x[0])-1)),np.percentile(x,[10,90]).round(2))
if len(p)==6:
    a,b=np.median(p[:3],axis=0),np.median(p[3:],axis=0)
    print('repeat rho',round(rho(a,b),3))
    for i in range(3):print(labels[i],labels[i+3],round(rho(p[i],p[i+3]),3))
# Hold all observations at each offset together when randomizing position labels.
m=10000
null=np.stack([rng.permutation(128) for _ in range(m)])
x=rank(avg).astype(float)
power=strength(x)
maxnull=strength(x[null]).max(axis=1)
for k in np.argsort(-power)[:5]:
    print('period %.3f lines, max-spectrum p %.4f'%(128/(1+k),(1+sum(maxnull>=power[k]))/(1+m)))
left,right=rank(avg[:64])-31.5,rank(avg[64:])-31.5
perm=np.stack([rng.permutation(right) for _ in range(m)])
print('two-sided rho64 p',round((1+sum(abs(perm@left)>=abs(left@right)))/(m+1),4))
with open('lineprofile.csv','w') as f:
    w=csv.writer(f,lineterminator='\n')
    w.writerow(['line','bytes',*labels,'median_pct'])
    for i in range(128):
        w.writerow([i,64*i,*np.round(p[:,i],4),round(avg[i],4)])
