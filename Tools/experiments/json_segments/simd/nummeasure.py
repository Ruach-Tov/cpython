import _json
from numbench import *
from nesteddocs import files,root
import statistics as st
if "--control" in sys.argv:
 mods["staged"]=load("./staged.so")
 rng.seed(710)
def workload():
 for k in 'floats random repeat integer small ids boolean null mixed matrix rows events records logs'.split():
  yield k,False,payload(k)
 for name in files:
  path=root/name
  if path.exists():
   x=json.loads(path.read_bytes())
   for a in (True,False):yield name.split('/')[0],a,x
def main():
 w=csv.writer(sys.stdout,lineterminator='\n')
 w.writerow(['case','ascii','variant','result','peak','ns'])
 for k,a,x in workload():
  switch(_json)
  y=json.dumps(x,ensure_ascii=a)
  order=list(mods)
  peaks={m:[] for m in mods}
  for m in order:
   switch(mods[m])
   assert json.dumps(x,ensure_ascii=a)==y
   for i in range(3):
    peak,retained,size=measure(x,a,y)
    peaks[m].append(peak)
  samples={m:[] for m in mods}
  loops={}
  for m in mods:
   switch(mods[m])
   t=clock()
   for i in range(3):json.dumps(x,ensure_ascii=a)
   loops[m]=max(1,int(4500000/(clock()-t)))
  for i in range(17):
   rng.shuffle(order)
   for m in order:
    switch(mods[m])
    t=clock()
    for j in range(loops[m]):json.dumps(x,ensure_ascii=a)
    samples[m].append((clock()-t)/loops[m])
  for m in mods:
   w.writerow([k,int(a),m,sys.getsizeof(y),st.median(peaks[m]),round(st.median(samples[m]),1)])
  sys.stdout.flush()
if __name__=='__main__':main()
