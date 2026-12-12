from elbows import *
import _json
module=load('./firstsweep.so')
lib=ctypes.PyDLL('./firstsweep.so')
params=[ctypes.c_ssize_t.in_dll(lib,k) for k in ['first_limit','bare_limit','all_widths']]
off=sys.maxsize
def setup(p):
 if isinstance(p,tuple):
    switch(module)
    for val,k in zip(p,params):k.value=val
 else:switch(p)
def run(kind,n,x,a,policies,trials=13,target=320000,mode=''):
 switch(_json)
 exp=json.dumps(x,ensure_ascii=a)
 lengths=len(exp)
 for p in policies.values():
    setup(p)
    assert json.dumps(x,ensure_ascii=a)==exp,(kind,n,a)
 del exp
 def dump():json.dumps(x,ensure_ascii=a)
 start=clock()
 for i in range(3):dump()
 loops=max(1,min(2000,int(target*3/max(1,clock()-start))))
 order=list(policies)
 samples={k:[] for k in policies}
 for _ in range(trials):
    rng.shuffle(order)
    for k in order:
        setup(policies[k])
        start=clock()
        for i in range(loops):dump()
        samples[k].append((clock()-start)/loops)
 print(json.dumps(dict(kind=kind,n=n,ascii=a,chars=lengths,mode=mode,runs=loops,ns=samples)),flush=True)
def make(n,shape,kind):
 r=random.Random(n*29+23)
 s={'sparse':'a'*(n-1)+'\n','clean':'a'*n,'hex':'a'*(n-1)+'\0','latin':'é'*(n-1)+'\n','bmp':'猫'*(n-1)+'\n','emoji':'🐈'*(n-1)+'\n','half':r.randbytes(n-1).translate(bytes([97,10]*128)).decode()+'\n'}[kind]
 if shape=='bare':return s
 if shape=='one':return [s]
 if shape=='four':return [s]+[str(i)+s[1:] for i in range(3)]
 if shape=='key':return {s:42}
 if shape=='value':return {'field':s}
 if shape=='both':return {s:s[::-1]}
 if shape=='record':return [{'id':i,'ok':True,'data':s} for i in range(16)]
 if shape=='deep':
    for i in range(24):s=[{'node':s}]
    return s
 if shape=='latewide':return [s,'🐈']
 if shape=='tail':return [s]+['text']*128
 if shape=='repeat':return [s]*16
 raise ValueError(shape)
if __name__=='__main__':
 cases=[]
 for shape in ['bare','one','four','key','value','both','deep','record','latewide','tail','repeat']:
  for kind in (['sparse','half','hex','latin','bmp','emoji','clean'] if shape in ('one','bare') else ['sparse','half']):
   if shape=='bare' and kind in ('bmp','emoji'):continue
   for n in [4,8,16,24,32,48,64,96,128,192,256,384,512,768,1024,2048,4096,16384,65536,131072]:
    for a in (False,True):
     cases.append((shape,kind,n,a))
 rng.shuffle(cases)
 for shape,kind,n,a in cases:
    x=make(n,shape,kind)
    p={'off':(off,off,0),'on':(0,off,1)} if shape!='bare' else {'off':(off,off,0),'on':(off,0,0)}
    run(shape,n,x,a,p,13,250000,kind)
