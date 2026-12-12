"""Displace the scalar cached encoder by whole lines with constant total padding."""
import sys
import csv,subprocess as sp
from pathlib import Path
names=['np_visit','np_emit_leaf','np_emit','encoder_call','json_decimal']
def inspect(path):
    syms={a[2]:int(a[0],16) for row in sp.check_output(['nm',path],text=True).splitlines()
          if len(a:=row.split())==3 and a[2] in names}
    sections={a[1]:int(a[3],16) for row in sp.check_output(['objdump','-h',path],text=True).splitlines()
              if len(a:=row.split())>=4 and a[1] in ('.rodata','.data','.got')}
    return [syms[k] for k in names]+[sections[k] for k in ('.rodata','.data','.got')]
if __name__=='__main__':
    count=int(sys.argv[1]) if len(sys.argv)>1 else 128
    for i in range(count+1):
        Path('linepad.s').write_text('.text\n'+(f'.space {64*i},0x90\n' if i else '')+
                                     '.section .note.GNU-stack,"",@progbits\n')
        sp.run(['as','linepad.s','-o',f'linepad{i}.o'],check=True)
    with open(f'linemap{count}.csv','w') as out:
        w=csv.writer(out,lineterminator='\n')
        w.writerow(['line',*names,'rodata','data','got'])
        for i in range(count):
            path=f'line{i}.so'
            sp.run(['gcc','-shared',f'linepad{i}.o','cache.o',f'linepad{count-i}.o',
                    'dec.o','regpack.o','-o',path],check=True)
            addr=inspect(path)
            if not i:base=addr
            assert addr==[x+64*i for x in base[:4]]+base[4:],(i,base,addr)
            w.writerow([i,*map(hex,addr)])
