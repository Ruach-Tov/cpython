from elbows import *
import _json
for name in sys.argv[1:]:
 p=load('./'+name+'.so')
 for a in [False,True]:
  for i in range(256):
   x=['\n','\t',*[('x'*j+chr(i)+chr(k)+'"') for k in range(256) for j in (0,1)]]
   switch(_json); expected=json.dumps(x,ensure_ascii=a)
   switch(p); assert json.dumps(x,ensure_ascii=a)==expected
 print(name,'passed all byte pairs')
