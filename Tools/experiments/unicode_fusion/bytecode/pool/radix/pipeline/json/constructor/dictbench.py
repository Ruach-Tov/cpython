import csv,sys,os,json,importlib.util,random,time,timeit,_json
import json.encoder as e
import official_dumps as b
def load(name):
    spec=importlib.util.spec_from_file_location('_json', './'+name+'.so')
    m=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m
mods={'stock':_json,'v5':load('v5'),'ctor':load('ctor')}
def select(m):
    e.c_make_encoder=m.make_encoder
    e.encode_basestring=m.encode_basestring
    e.encode_basestring_ascii=m.encode_basestring_ascii
def bench():
    rng=random.Random(211)
    write=csv.writer(sys.stdout,lineterminator='\n').writerow
    write(['cpu','case','stage','round',*mods])
    for cpu in range(1,9):
        os.sched_setaffinity(0,{cpu})
        for case in b.CASES:
            obj=getattr(b,case)[0]
            select(_json)
            expected=json.dumps(obj)
            for stage,expr,n in [('setup','make(markers,default,escape,None,": ",", ",False,False,True)',24000),('reuse','enc(obj,0)',32000 if case=='EMPTY' else 6000),('dumps','dumps(obj)',5000 if case=='EMPTY' else 3000)]:
                if stage=='setup' and case!='EMPTY' or case in ('NESTED','HUGE') and stage!='dumps':continue
                if case=='NESTED':n=1200
                if case=='HUGE':n=2
                timers={}
                for name,m in mods.items():
                    select(m)
                    assert json.dumps(obj)==expected
                    make,markers,default,escape,dumps=m.make_encoder,{},json._default_encoder.default,m.encode_basestring_ascii,json.dumps
                    enc=make(markers,default,escape,None,": ",", ",False,False,True)
                    assert ''.join(enc(obj,0))==expected
                    timers[name]=timeit.Timer(expr,timer=time.process_time_ns,globals=locals().copy())
                    timers[name].timeit(max(1,n//3))
                for i in range(12):
                    order=rng.sample(list(mods),3) if i%3==0 else order[1:]+order[:1]
                    result={}
                    for k in order:
                        select(mods[k])
                        result[k]=timers[k].timeit(n)/n
                    write([cpu,case,stage,i,*[round(result[k],2) for k in mods]])
                sys.stdout.flush()
if __name__=='__main__':bench()
