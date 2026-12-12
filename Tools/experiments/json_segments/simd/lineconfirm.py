"""Fixed 64-line prediction from the first sweep, evaluated on independent trials."""
import numpy as np,csv
rng=np.random.default_rng(842)
initial=np.loadtxt('lineprofile.csv',skiprows=1,delimiter=',')[:,-1]
def phase(x):
    f=np.fft.rfft(x)[len(x)//64]*2/len(x)
    return round(-np.angle(f)*32/np.pi%64,2),round(abs(f),3)
print('initial phase, amplitude',phase(initial))
def read(cpu):
    a=np.full((41,256),np.nan)
    with open(f'line-{cpu}-3.csv') as f:
        for row in csv.DictReader(f):
            a[int(row['block']),int(row['line'])]=float(row['ns'])
    assert np.isfinite(a).all()
    return np.median(100*(a/np.median(a,axis=1,keepdims=True)-1),axis=0)
cpu=[2,7,8]
p=np.array([read(c) for c in cpu])
avg=np.median(p,axis=0)
with open('linevalidation.csv','w') as out:
    w=csv.writer(out,lineterminator='\n')
    w.writerow(['line','bytes','cpu2','cpu7','cpu8','median_pct'])
    for i in range(256):w.writerow([i,i*64,*p[:,i].round(4),round(avg[i],4)])
def test(v):
    # One-sided prediction. Slower near line 10 and faster near line 42.
    cos=np.cos((np.arange(len(v))-10)*np.pi/32)
    rank=np.argsort(np.argsort(v))
    observed=rank@cos
    trials=sum((rng.permutation(rank)@cos)>=observed for _ in range(10000))
    print('phase,amplitude',phase(v),'projection',round(v@cos*2/len(v),3),
          'rank p',round((1+trials)/10001,4))
for c,x in zip(cpu,p):print(c,phase(x))
print('all')
test(avg)
print('new offsets only')
test(avg[128:])
for j,v in enumerate(avg.reshape(4,64)):
    print('page',j,phase(v),'median by eighth',np.median(v.reshape(8,8),axis=1).round(2))
