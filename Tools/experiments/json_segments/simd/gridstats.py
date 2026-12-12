"""Evaluate marginal, joint and relative-placement effects on a fresh repeat."""
from gridbuild import pairs,steps
import csv,numpy as np
cpus=(2,7,8)
def read(pair,rep,cpu):
    t=np.full((25,16,16),np.nan)
    with open(f'grid-{pair}-{rep}-{cpu}.csv') as f:
        for row in csv.DictReader(f):
            t[int(row['round']),int(row['y'])//4,int(row['x'])//4]=float(row['ns'])
    assert np.isfinite(t).all()
    return np.median(100*(t/np.median(t,axis=(1,2),keepdims=True)-1),axis=0)
def split(z):
    # Remove the typical effect of each axis before testing the interaction.
    r=z.copy()
    for _ in range(8):
        for axis in (0,1):r-=np.median(r,axis=axis,keepdims=True)
    return z-r,r
def rank(a):
    a=a.flatten()
    _,idx,count=np.unique(a,return_inverse=True,return_counts=True)
    return (count.cumsum()-(count+1)/2)[idx]
def corr(a,b):return float(np.corrcoef(rank(a),rank(b))[0,1])
def relative(z):
    i=np.arange(16)
    return np.array([np.median(z[(i+j)%16,i]) for j in i])
def gap(a,b):
    # Compare best and worst quarter as chosen by the first repeat.
    i=np.argsort(a.ravel())
    k=i.size//4
    return float(np.median(b.ravel()[i[-k:]])-np.median(b.ravel()[i[:k]]))
def evaluate(pair,p):
    a,b=np.median(p,axis=1)
    add1,r1=split(a)
    add2,r2=split(b)
    combined=np.median(p,axis=(0,1))
    print(pair,'repeat rank correlations and held-out slow-fast gaps (points)')
    for label,u,v in [('full',a,b),('additive',add1,add2),('interaction',r1,r2),
                      ('relative',relative(r1),relative(r2))]:
        print(label,'%.3f %.3f'%(corr(u,v),gap(u,v)))
    for i,k in enumerate(pair):
        u,v=np.median(a,axis=i),np.median(b,axis=i)
        print(k,'rho %.3f gap %.3f'%(corr(u,v),gap(u,v)),np.median(combined,axis=i).round(2))
    print('median profile p10 p90',np.percentile(combined,[10,90]).round(2))
    return combined,split(combined)[1]
if __name__=='__main__':
    with open('gridprofile.csv','w') as out:
        w=csv.writer(out,lineterminator='\n')
        w.writerow(['pair','x','y',*[f'rep{r}cpu{c}' for r in (1,2) for c in cpus],'median','residual'])
        for pair in pairs:
            p=np.array([[read(pair,r,c) for c in cpus] for r in (1,2)])
            z,res=evaluate(pair,p)
            for j,y in enumerate(steps):
                for i,x in enumerate(steps):
                    w.writerow([pair,x,y,*np.round(p[:,:,j,i].flatten(),4),round(z[j,i],4),round(res[j,i],4)])
