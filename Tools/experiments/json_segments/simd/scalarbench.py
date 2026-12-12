from firstbench import *
import _json
p={'stock':_json,'checked':load('./checkedarray.so'),'scalar':load('./scalar.so')}
def data(k,n):
 r=random.Random(479)
 if k=='ints':return [r.randrange(-10**8,10**8) for _ in range(n)]
 if k=='ids':return [r.randrange(2**60,2**63) for _ in range(n)]
 if k=='tiny':return list(range(n))
 if k=='flags':return [r.choice((True,False,None)) for _ in range(n)]
 if k=='float':return [r.random()*100 for _ in range(n)]
 if k=='prices':return [i*0.25 for i in range(n)]
 if k=='mixed':return [v for i in range(n//8) for v in (i,'row'+str(i),i*0.25,True,None,'x\n','é',False)]
 if k=='late':return ['line'+str(i)+'\n' for i in range(n-1)]+[42]
 if k=='clean':return ['line'+str(i) for i in range(n)]
 if k=='nested':return [i if i%4 else {'x':i} for i in range(n)]
cases=[(k,n,a) for k in 'ints ids tiny flags float prices mixed late clean nested'.split() for n in (8,128,4096) for a in (True,False)]
confirm = '--confirm' in sys.argv
if confirm: rng.seed(891 if "--repeat" in sys.argv else 2237)
rng.shuffle(cases)
for k,n,a in cases:run(k,n,data(k,n),a,p,25 if confirm else 17,1500000 if confirm else 650000)
