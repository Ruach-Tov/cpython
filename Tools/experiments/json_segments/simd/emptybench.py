"""Paired within-process corroboration and setup measurements (nanoseconds)."""
from check import switch,load
import itertools,statistics
import _json,gc,os,time,random,json,csv,sys
from timeit import Timer
def pin():
    allowed=os.sched_getaffinity(0)
    os.sched_setaffinity(0,{2 if 2 in allowed else min(allowed)})
def cases():
    for name,f,one in [('dict',dict,{'x':1}),('list',list,[1]),('tuple',tuple,(1,))]:
        yield name,f()
        yield name+'_one',one
        yield name+'_nested',{'items':[f()]}
        yield name+'_shared',[f()]*512
        if f!=tuple:yield name+'_distinct',[f() for _ in range(512)]
    yield 'record',{'id':123,'name':'Alice','attributes':{},'tags':[],'errors':()}
    yield 'records',[{'id':i,'attributes':{},'tags':[],'errors':()} for i in range(256)]
    yield 'mixed',[[{},(),[]] for _ in range(256)]
def main():
    pin()
    rng=random.Random(394)
    gc.disable()
    mods={'stock':_json,'cdecimal':load('cdecimal'),'emptyfast':load('emptyfast')}
    writer=csv.writer(sys.stdout,lineterminator='\n')
    writer.writerow(['case','block',*mods])
    paired='--balanced' in sys.argv
    for k,x in cases():
        switch(_json)
        ref=json.dumps(x)
        modes=['dumps','reuse','construct_call','construct'] if k in ('list','dict','tuple') else ['dumps']
        for mode in modes:
            timers={}
            for name,m in mods.items():
                switch(m)
                assert json.dumps(x)==ref
                args=({},None,m.encode_basestring_ascii,None,': ', ', ',False,False,True)
                call=m.make_encoder(*args)
                assert ''.join(call(x,0))==ref
                expr=dict(dumps='dumps(x)',reuse='call(x,0)',construct='make(*args)',
                          construct_call='make(*args)(x,0)')[mode]
                t=Timer(expr,globals=dict(dumps=json.dumps,x=x,call=call,make=m.make_encoder,args=args))
                t.timeit(40)
                timers[name]=t
            loops=max(8,min(60000,int(.003*40/timers['emptyfast'].timeit(40))))
            for i in range(31):
                if paired:
                    orders=list(itertools.permutations(mods))*3
                    rng.shuffle(orders)
                    batch=max(2,loops//18)
                    samples={name:[] for name in mods}
                    for order in orders:
                        for name in order:
                            switch(mods[name])
                            samples[name].append(timers[name].timeit(batch)*1e9/batch)
                    writer.writerow([k+'_'+mode,i,*[round(statistics.median(samples[name]),2) for name in mods]])
                    continue
                order=list(mods)
                rng.shuffle(order)
                times={}
                for name in order:
                    switch(mods[name])
                    times[name]=round(timers[name].timeit(loops)*1e9/loops,2)
                writer.writerow([k+'_'+mode,i,*[times[name] for name in mods]])
            sys.stdout.flush()
if __name__=='__main__':main()
