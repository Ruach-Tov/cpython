from firstbench import *
from nestedbench import data
from peak import measure
import _json,csv
mods={'stock':_json,**{k:load('./'+v+'.so') for k,v in [('v2','nested'),('float','deferred'),('array','runs'),('both','combinednum')]}}
def payload(k):
 n=65536
 r=random.Random(123)
 if k=='floats':return [i*.125 for i in range(n)]
 if k=='random':return [r.random()*100 for i in range(n)]
 if k=='repeat':return [3.141592653589793]*n
 if k=='integer':return list(range(n))
 if k=='small':return [1]*n
 if k=='ids':return [r.randrange(2**61,2**63) for i in range(n)]
 if k=='boolean':return [True,False]*(n//2)
 if k=='null':return [None]*n
 if k=='mixed':return [v for i in range(n//4) for v in (i,i*.125,True,'x')]
 if k=='rows':return [[r.random() for i in range(64)] for j in range(1024)]
 return data(k,2048 if k=='matrix' else 512)
if __name__=='__main__':
 cases='floats random repeat integer small ids boolean null mixed matrix rows events records logs'.split()
 rng.shuffle(cases)
 for k in cases:
  x=payload(k)
  run(k,len(x),x,False,mods,15,1400000)
