# Build and use a counter-enabled module separately from the timed version.
from firstbench import *
import firstbuild as b
from pathlib import Path
import _json
s=Path('nested.c').read_text()
key='    if (np_visit(&p,v,0)) {'
assert s.count(key)==1
s=s.replace(key,key+'\n        nested_hits++;')
b.src='size_t nested_hits;\n'+s[s.index('#define PREFLIGHT'):]
b.src='#include <stddef.h>\n'+b.src
b.build('nestedtrace',128,32,0)
mod=load('./nestedtrace.so')
hits=ctypes.c_size_t.in_dll(ctypes.PyDLL('./nestedtrace.so'),'nested_hits')
def check(x,expect,**kw):
 for a in [True,False]:
  switch(_json)
  want=json.dumps(x,ensure_ascii=a,**kw)
  switch(mod)
  hits.value=0
  assert json.dumps(x,ensure_ascii=a,**kw)==want
  assert hits.value==expect,(hits.value,expect)
# Use precisely the benchmark data generators.
from nestedbench import data, cases
for k,n in sorted({(k,n) for k,n,a in cases}):
 check(data(k,n),k!='flat' or n==1)
check({'empty':{},'shared':[(),[],{'🐈':['猫',True]}]},1)
check({1:2,3.5:'🐈',None:True},1)
check({'a':[1,2]},0,sort_keys=True)
check({'a':[1,2]},0,indent=2)
check({'a':[1,2]},0,separators=('🐈',':'))
check({'a':2**2048},0)
check({(1,):1},0,skipkeys=True)
check([1,2,3],0)
x=0
for i in range(97):x=[x]
check(x,0)
check({'x':[None]*1048576},0)
print('All benchmark paths and 10 boundary cases verified in both modes.')
from nesteddocs import root,files
for name in files:
 if (root/name).is_file():
  check(json.loads((root/name).read_bytes()),1)
  print('Verified recursive plan:',name)
