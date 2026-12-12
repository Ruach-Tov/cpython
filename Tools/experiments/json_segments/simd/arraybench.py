from firstbench import *
import _json
p={k:load('./'+k+'.so') for k in ['memo','fusedarray','checkedarray']}
p['stock']=_json
def data(shape,n,m):
 if shape=='tail':return make(n,shape,m)
 count=min(4096,max(16,262144//n))
 if shape=='repeat':return [make(n,'bare',m)]*count
 if shape=='mixed':return [make(n,'bare',m)]+['abc']*127+[42]
 if shape=='records':return make(n,'record',m)
 s=make(n,'bare',m)
 x=[str(i).zfill(4)+s[4:] for i in range(count)]
 if shape=='late':x[-2]=42
 return x
confirm = "--confirm" in sys.argv
if confirm: rng.seed(991)
cases=[]
for shape in ['distinct','repeat','tail','mixed','late','records']:
 for n in [8,32,128,1024,4096,65536]:
  for m in (['sparse','clean','half','latin'] if shape=='distinct' else ['sparse']):
   for a in [True,False]:cases.append((shape,n,m,a))
rng.shuffle(cases)
for sh,n,m,a in cases:run(sh,n,data(sh,n,m),a,p,21 if confirm else 13,1000000 if confirm else 450000,m)
