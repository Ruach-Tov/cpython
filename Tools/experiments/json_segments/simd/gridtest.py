"""Are the same row/column combinations predictably fast in both passes?"""
import numpy as np
from gridstats import rank,corr,split,pairs,relative
rng=np.random.default_rng(20261212)
def perm(a,b):
    x=rank(a).reshape(a.shape)
    y=rank(b).reshape(b.shape)
    x-=x.mean()
    y-=y.mean()
    obs=(x*y).sum()
    count=0
    for _ in range(9999):
        ys=y[rng.permutation(len(y))]
        if y.ndim==2:ys=ys[:,rng.permutation(y.shape[1])]
        count+=int((x*ys).sum()>=obs)
    return 'rho %.3f, p %.4f'%(corr(a,b),(count+1)/10000)
for j,k in enumerate(pairs):
    z=np.loadtxt('gridprofile.csv',delimiter=',',skiprows=1,usecols=range(3,9))[256*j:256*(j+1)]
    a,b=[np.median(q,axis=1).reshape(16,16) for q in (z[:,:3],z[:,3:])]
    r,s=split(a)[1],split(b)[1]
    print(k,'full',perm(a,b),'residual',perm(r,s),'relative',perm(relative(r),relative(s)))
    for d,label in enumerate(k):
        x,y=np.median(a,axis=d),np.median(b,axis=d)
        print(label,perm(x,y))
