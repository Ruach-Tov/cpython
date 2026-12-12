"""Incremental traced heap during one warm dumps call, in bytes."""
import csv,gc,hashlib,json,random,statistics,sys,tracemalloc
from nestedbench import data,cases,p,load,switch
from nesteddocs import root,files
mods={'stock':p['stock'],'fork':load('./new312.so'),'lean':load('./lean.so'),
      'scalar':p['scalar'],'v2':p['nested']}
def inputs():
    digests={r['package_file']:r['sha256'] for r in csv.DictReader(open('nested-documents.csv'))}
    for name in files:
        if not (root/name).exists():continue
        raw=(root/name).read_bytes()
        assert hashlib.sha256(raw).hexdigest()==digests[name]
        x=json.loads(raw)
        for a in (False,True):yield 'document',name.split('/')[0],len(raw),a,x
    for k,n,a in cases:yield 'synthetic',k,n,a,data(k,n)
    for k,x in [('floats',[i*.125 for i in range(65536)]),
                ('booleans',[True,False]*32768),('tiny_ints',[1]*65536),
                ('wide_last',['x'*1024]*4096+['🐈']),
                ('long_first',['x'*4194304+'\n']+['hi']*128),
                ('bare','x'*4194304+'\n')]:
        for a in (False,True):yield 'extra',k,len(x),a,x

def measure(x,a,expected):
    tracemalloc.start(1)
    y=json.dumps(x,ensure_ascii=a)
    current,peak=tracemalloc.get_traced_memory()
    tracemalloc.stop()
    assert y==expected
    return peak,current,sys.getsizeof(y)

def main():
    rng=random.Random(708)
    w=csv.writer(sys.stdout,lineterminator='\n')
    w.writerow(['group','case','n','ascii','encoder','result','retained','peak','min_peak','max_peak','peak_above_result'])
    for group,k,n,a,x in inputs():
        switch(mods['stock'])
        expected=json.dumps(x,ensure_ascii=a)
        order=list(mods)
        samples={m:[] for m in order}
        for m in order:
            switch(mods[m])
            assert json.dumps(x,ensure_ascii=a)==expected
        for _ in range(5):
            rng.shuffle(order)
            for m in order:
                switch(mods[m])
                samples[m].append(measure(x,a,expected))
        for m,s in samples.items():
            peaks,retained,sizes=zip(*s)
            peak=statistics.median(peaks)
            assert len(set(sizes))==1
            w.writerow([group,k,n,int(a),m,sizes[0],statistics.median(retained),
                        peak,min(peaks),max(peaks),peak-sizes[0]])
        sys.stdout.flush()
if __name__=='__main__':main()
