"""Linux child-process high-water cross-check. Run each case in a fresh interpreter."""
import os,resource,subprocess,sys,csv,statistics
from peak import mods,switch,json,data,gc
def build(k):
 if k=='logs':return data('logs',4096)
 if k=='long_first':return ['x'*(16*1024*1024)+'\n']+['hi']*128
 if k=='matrix':return data(k,30000)
 if k=='floats':return [i*.125 for i in range(1000000)]
 if k=='records':return data(k,100000)
 if k=='wide_last':return ['x'*1024]*16384+['🐈']
 raise ValueError(k)
def child(k):
 x=build(k)
 for m in ('stock','scalar','v2'):
  switch(mods[m]);json.dumps([{'a':1,'b':0.25,'c':'a\n'}])
 gc.collect()
 import ctypes
 ctypes.CDLL(None).malloc_trim(0)
 for m in ('stock','scalar','v2'):
  switch(mods[m])
  for _ in range(3):
   pid=os.fork()
   if pid==0:
    before=resource.getrusage(0).ru_maxrss
    y=json.dumps(x,ensure_ascii=False)
    after=resource.getrusage(0).ru_maxrss
    print(k,m,before,after,sys.getsizeof(y),hash(y),flush=True)
    os._exit(0)
   assert os.waitpid(pid,0)[1]==0
def main():
 w=csv.writer(sys.stdout,lineterminator='\n')
 w.writerow(['case','encoder','start_hwm_kib','end_hwm_kib','increase_kib','result_bytes'])
 for k in ['logs','long_first','wide_last','records','matrix','floats']:
  lines=subprocess.check_output([sys.executable,__file__,k],text=True).splitlines()
  assert len(lines)==9 and len({s.split()[-1] for s in lines})==1
  for line in lines:
   _,m,b,a,size,_=line.split()
   w.writerow([k,m,b,a,int(a)-int(b),size])
  sys.stdout.flush()
if __name__=='__main__':
 if len(sys.argv)>1:child(sys.argv[1])
 else:main()
