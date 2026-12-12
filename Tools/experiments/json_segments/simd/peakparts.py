"""Snapshot live heap capacities just before result allocation on a separate build."""
from pathlib import Path
import ctypes,csv,sys
import firstbuild as b
from peak import inputs,mods,switch,json,load
s=Path('nested.c').read_text()
for key,fields in [
 ('p.out = PyUnicode_New(p.total,p.maxchar);',('p.ops==p.local ? 0 : p.capacity*2','p.cap','p.used','p.w.cap*8')),
 ('out = PyUnicode_New(total,maxchar);',('n<=128 ? 0 : n*2','cap','used','w.cap*8')),
 ('out = PyUnicode_New(total, maxchar);',('n<=128 ? 0 : n*2','0','0','w.cap*8')),
 ('PyObject *out = PyUnicode_New(size, ascii_only ? 127 : PyUnicode_MAX_CHAR_VALUE(source));',('0','0','0','state.cap*8'))]:
 assert s.count(key)==1
 s=s.replace(key,''.join(f'peakfields[{i}]={v};' for i,v in enumerate(fields))+key)
b.src='uint64_t peakfields[4];\n'+s[s.index('#define PREFLIGHT'):]
b.build('peakparts',128,32,0)
m=load('./peakparts.so')
fields=(ctypes.c_uint64*4).in_dll(ctypes.PyDLL('./peakparts.so'),'peakfields')
w=csv.writer(sys.stdout,lineterminator='\n')
w.writerow(['group','case','n','ascii','instructions','number_capacity','number_used','mask_capacity'])
for g,k,n,a,x in inputs():
 switch(mods['stock'])
 expected=json.dumps(x,ensure_ascii=a)
 switch(m)
 fields[:]=[0]*4
 assert json.dumps(x,ensure_ascii=a)==expected
 w.writerow([g,k,n,int(a),*fields])
