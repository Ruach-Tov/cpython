from firstbench import *
import _json
p={'stock':_json,'scalar':load('./scalar.so'),'nested':load('./nested.so')}
def data(k,n):
 if k=='records':return [{'id':i,'name':'row'+str(i),'active':bool(i%2),'count':i*3} for i in range(n)]
 if k=='events':return {'events':[{'id':2**55+i,'tags':('a','b\n',None),'metrics':{'p':i*.125,'ok':True}} for i in range(n)]}
 if k=='matrix':return [list(range(i,i+32)) for i in range(n)]
 if k=='tuples':return tuple((i,i+1,'abc') for i in range(n))
 if k=='mapping':return {'field'+str(i):i for i in range(n)}
 if k=='numbers':return {i:(i*0.125,i**2) for i in range(n)}
 if k=='unicode':return [{'cat':'猫🐈','text':'café'+str(i)+'\n'} for i in range(n)]
 if k=='logs':return [{'id':i,'msg':str(i)+'x'*4096+'\n'} for i in range(n)]
 if k=='shared':return [{'value':'v'*1024+'\n','a':[True,False,None]}]*n
 if k=='empty':return [[{},(),[]] for i in range(n)]
 if k=='flat':return list(range(n))
 if k=='deep':
  x='x'
  for j in range(n):x={'row':[x]}
  return x
 raise ValueError(k)
cases=[(k,n,a) for k in 'records events matrix tuples mapping numbers unicode logs shared empty flat deep'.split() for n in ((4,16,40) if k=='deep' else (1,32,512)) for a in (True,False)]
if __name__=='__main__':
    confirm='--confirm' in sys.argv
    if confirm:rng.seed(2351)
    rng.shuffle(cases)
    for k,n,a in cases:run(k,n,data(k,n),a,p,21 if confirm else 13,950000 if confirm else 420000)
