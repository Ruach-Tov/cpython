exec(open('differential.py').read().split('verify(bytes')[0])
mods=[load('./memo.so')]
for n in [127,128,129,255,256,4095,4096,65536,1000001]:
 for m in ['clean','sparse','hex','half','latin','bmp','emoji']:
  s=make(n,'bare',m)
  for k in [15,16,17,129]:
   verify([s]+['text']*(k-1))
   verify([s[:-1]+'\x7f']+['🐈']*(k-1))
print(count,'memo comparisons passed')
for n in (128,1024,65536,1000000):
 for mode in ('sparse','half','hex','clean'):
  s=make(n,'bare',mode)
  for x in ([s]+[42]*16,[s,{'a':s},None]+['x']*14,[s]+['text']*128,[s,'x\n','y\0','🐈']*4):
   verify(x)
   verify(tuple(x))
print(count,'total')
