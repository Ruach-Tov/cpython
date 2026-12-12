"""Measure incremental Linux high-water RSS in freshly forked children."""
import csv,ctypes,gc,os,resource,subprocess,sys
from numbench import mods,switch,json
from peakrss import build

def child(k):
    x=build(k)
    names=('stock','v2','both')
    for m in names:
        switch(mods[m])
        json.dumps([{'a':1,'b':0.25,'c':'a\n'}])
    gc.collect()
    ctypes.CDLL(None).malloc_trim(0)
    for m in names:
        switch(mods[m])
        for _ in range(3):
            pid=os.fork()
            if pid==0:
                before=resource.getrusage(0).ru_maxrss
                y=json.dumps(x,ensure_ascii=False)
                after=resource.getrusage(0).ru_maxrss
                print(m,before,after,sys.getsizeof(y),hash(y),flush=True)
                os._exit(0)
            _,status=os.waitpid(pid,0)
            assert status==0

def main():
    w=csv.writer(sys.stdout,lineterminator='\n')
    w.writerow(['case','encoder','start_hwm_kib','end_hwm_kib','increase_kib','result_bytes'])
    for k in ['floats','matrix','records','logs']:
        lines=subprocess.check_output([sys.executable,__file__,k],text=True).splitlines()
        assert len(lines)==9 and len({s.split()[-1] for s in lines})==1
        for line in lines:
            m,b,a,size,_=line.split()
            w.writerow([k,m,b,a,int(a)-int(b),size])

if __name__=='__main__':
    if len(sys.argv)>1:child(sys.argv[1])
    else:main()
