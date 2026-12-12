"""Give each hot body one independent page of slack in the original GCC assembly."""
import csv,itertools,subprocess as sp,sysconfig
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from linebuild import inspect,names
steps=range(0,64,4)
pairs=['VL','VE','LE']
def point(pair,x,y):
    d=dict(zip(pair,(x,y)))
    return tuple(d.get(k,0) for k in 'VLE')
def stem(p):return 'grid_%d_%d_%d'%p
def build(p):
    path=stem(p)
    asm=src
    for f,i in zip(names,p):
        start='\n'+f+':\n'
        end='\t.size\t'+f+', .-'+f+'\n'
        assert asm.count(start)==asm.count(end)==1
        if i:asm=asm.replace(start,f'\n.space {i*64},0x90'+start)
        asm=asm.replace(end,end+f'.space {4096-i*64},0x90\n')
    sp.run(['as','-o',path+'.o'],input=asm,text=True,check=True)
    sp.run(['gcc','-shared','-o',path+'.so',path+'.o','dec.o','regpack.o'],check=True)
    Path(path+'.o').unlink()
    return inspect(path+'.so')
if __name__=='__main__':
    inc=sysconfig.get_path('include')
    sp.run(['gcc','-O3','-fPIC','-I'+inc,'-I'+inc+'/internal','-DDEFER_FLOAT=1',
            '-DARRAY_RUNS=1','-S','emptyfast.c','-o','grid.s'],check=True)
    src=Path('grid.s').read_text()
    points=list(dict.fromkeys(point(pair,x,y) for pair in pairs for x,y in itertools.product(steps,repeat=2)))
    with open('gridmap.csv','w') as out, ThreadPoolExecutor(3) as pool:
        w=csv.writer(out,lineterminator='\n')
        w.writerow(['V','L','E',*names,'rodata','data','got'])
        for i,(p,addr) in enumerate(zip(points,pool.map(build,points))):
            if not i:base=addr
            assert addr==[b+64*j for b,j in zip(base,p)]+base[3:],(p,base,addr)
            w.writerow([*p,*map(hex,addr)])
            if i%32==0:out.flush()
