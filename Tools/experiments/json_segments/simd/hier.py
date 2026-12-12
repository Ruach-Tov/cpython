from pathlib import Path
import sys,sysconfig,subprocess
def build(name,level,size='hierarchy.h',trav='traverse.h'):
 s=Path('lean.c').read_text()
 a=s.index('static VEC Py_ssize_t vsize')
 b=s.index('#define JSON_LEAF_MIN',a)
 s=s[:a]+Path(size).read_text()+'\n'+s[b:]
 i=s.index('    for(Py_ssize_t i=0;i<n;i+=64)')
 s=f'#define LEVEL {level}\n'+s[:i]+Path(trav).read_text()+s[i:]
 Path(name+'.c').write_text(s)
 if '--source-only' in sys.argv: return
 inc=sysconfig.get_path('include')
 subprocess.run(['gcc','-O3','-shared','-fPIC','-I'+inc,'-I'+inc+'/internal',name+'.c','regpack.o','-o',name+'.so'],check=True)
if __name__=='__main__':
 for level in (2,3):build('h'+str(level),level)
