from elbows import *
import _json
mods=[load('./'+name+'.so') for name in ('vfuse','again','full','lean','limit')]
r=random.Random(605)
cnt=0
for n in (0,1,15,16,30,31,32,33,34,62,63,64,65,95,96,97,127,128,129,1023,1024,1025,4095,4096,4097):
 for chars in ['aZ98\b\f\n\r\t"\\','a\n','\n','éÿa\n','\x7f\t','abc\x00','\x00','\x0b\x01\x02\x00\x1fä','猫\x00🐈']:
  x=['\n','\n\r']+[''.join(r.choices(chars,k=n)) for i in range(13)]
  x+=[x[-1]]*3
  for a in (False,True):
   switch(_json);expected=json.dumps(x,ensure_ascii=a)
   for m in mods:
    switch(m); assert json.dumps(x,ensure_ascii=a)==expected
    cnt+=1
print(cnt,'boundary checks passed')
