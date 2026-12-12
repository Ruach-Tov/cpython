"""Run with the patched 3.12.10 interpreter and rebuilt _json."""
import sys,gc,json,_json,textwrap,html
assert json.encoder.c_make_encoder is _json.make_encoder
probe=sys._str_life
producers=['concat','append','join','repeat','slice','writer','json_internal','unclassified']
ends=['freed','resized','live']
sizes=['small','medium','large']
simple={'key1':0,'key2':True,'key3':'value','key4':'foo','key5':'string'}
nested={'key1':0,'key2':simple,'key3':'value','key4':simple,'key5':simple,'key':'ąćż'}
cases=[(x,range(n)) for x,n in [({},2000),(simple,1000),(nested,1000),([nested]*1000,1)]]
records=[{'id':i,'name':'Heath & Quill','title':'weather ☀','readings':[i/8,0.125]} for i in range(1000)]
words=['a concise string with a few ordinary words '+str(i) for i in range(1000)]
paragraph=' '.join(words)
source=open('Lib/json/encoder.py').read()
def dumps_cases():
    for x,counts in cases:
        for _ in counts:json.dumps(x)
def json_bytes():
    for row in records:json.dumps(row).encode()
def ndjson():
    return '\n'.join(json.dumps(r) for r in records).encode()
def log_lines():
    return '\n'.join(f"{r['id']:06d} {r['name']} {r['title']}" for r in records).encode()
def html_table():
    rows=[f"<tr><td>{r['id']}</td><td>{html.escape(r['name'])}</td></tr>" for r in records]
    return ('<table>'+''.join(rows)+'</table>').encode()
def wrap():
    return textwrap.fill(paragraph,width=72).encode()
def compile_module():
    compile(source,'encoder.py','exec')
def concat_chain():
    for w in words:('<'+w+'>'+'!').encode()
def append_loop():
    s=''
    for w in words:s+=w
    return s.encode()
def slice_join():
    return '|'.join(w[2:-1] for w in words).encode()
def hash_join():
    d={w[2:-1]:i for i,w in enumerate(words)}
    return '|'.join(d).encode()
def measure(fn):
    fn()
    gc.collect()
    probe(True)
    fn()
    allocations,bytes_requested,lost,rows=probe(False)
    assert lost==0 and sum(r[5] for r in rows)==allocations
    for p,end,c,o,b,n,size in rows:
        print(fn.__name__,producers[p],ends[end],c,o,sizes[b],n,size,sep=',')
    def total(predicate,idx):
        return sum(r[idx] for r in rows if predicate(*r[:4]))
    def covered(p,e,c,o):return p!=7
    def eligible(p,e,c,o):return p!=7 and e==0 and c and not o
    def resized(p,e,c,o):return p!=7 and e==1
    def live(p,e,c,o):return p!=7 and e==2
    print(fn.__name__,allocations,bytes_requested,total(covered,5),total(eligible,5),
          total(covered,6),total(eligible,6),total(resized,5),total(live,5),sep=',',file=sys.stderr)
print('workload,producer,end,composed,other,size_bin,count,bytes')
print('workload,new,requested,tracked,candidates,payload,candidate_bytes,resized,live',file=sys.stderr)
for fn in (dumps_cases,json_bytes,ndjson,log_lines,html_table,wrap,compile_module,
           concat_chain,append_loop,slice_join,hash_join):
    measure(fn)
