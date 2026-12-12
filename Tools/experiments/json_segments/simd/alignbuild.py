"""Build multiple placements of the same three hot recursive functions."""
import csv,sysconfig,subprocess as sp
from pathlib import Path
inc=sysconfig.get_path('include')
flags=['gcc','-O3','-fPIC','-I'+inc,'-I'+inc+'/internal','-DDEFER_FLOAT=1','-DARRAY_RUNS=1','-DVECTOR_MIN=16']
functions=['np_visit','np_emit_leaf','np_emit']
variants=['base','line','half','all64']
offsets=[0,64,320,576,896,1216,1536,1984,2304,2688,3072,3776]
def build():
    src=Path('bothfast.c').read_text()
    for variant in variants:
        s=src
        if variant in ('half','line'):
            alignment=32 if variant=='half' else 64
            for f in functions:
                key='\n'+f+'(Nested *p,'
                assert s.count(key)==1
                s=s.replace(key,f'\n__attribute__((aligned({alignment})))'+key)
        Path('align'+variant+'.c').write_text(s)
        extra=['-falign-functions=64'] if variant=='all64' else []
        sp.run(flags+extra+['-c','align'+variant+'.c','-o','align'+variant+'.o'],check=True)
    with open('alignmap.csv','w') as out:
        w=csv.writer(out,lineterminator='\n')
        w.writerow(['padding','variant',*functions,'text'])
        for n in offsets:
            pad=[]
            if n:
                Path('alignpad.s').write_text(f'.text\n.space {n},0x90\n.section .note.GNU-stack,"",@progbits\n')
                sp.run(['gcc','-c','alignpad.s','-o','alignpad.o'],check=True)
                pad=['alignpad.o']
            for v in variants:
                name=f'align{v}{n}.so'
                sp.run(['gcc','-shared',*pad,'align'+v+'.o','vectorwidth.o','regpack.o','-o',name],check=True)
                syms={a[2]:int(a[0],16) for line in sp.check_output(['nm',name],text=True).splitlines() if len(a:=line.split())==3 and a[2] in functions}
                assert all(x%dict(base=16,half=32,line=64,all64=64)[v]==0 for x in syms.values())
                w.writerow([n,v,*[hex(syms[f]) for f in functions],sp.check_output(['size',name],text=True).splitlines()[1].split()[0]])
if __name__=='__main__':build()
