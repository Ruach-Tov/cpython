from elbows import *
v={k:(load('./'+k+'.so'),0,0) for k in sys.argv[1:]}
for mib in [0.5,4,16]:
 for n in ([128,512,1024,4096,16384] if mib==0.5 else [4096]):
  for k in (['random','clean','sparse','first'] if n==4096 else ['random']):
   inputs=random.Random(380)
   x=[]
   for i in range(int(mib*1048576)//n):
    z=inputs.randbytes(n-8).translate(bytes([97,10]*128)) if k in ['random','first'] else b'a'*(n-8)
    x.append((str(i).zfill(7)+(dict(first='\x00',sparse='\n').get(k,'a'))+z.decode()))
   measure(k+str(mib),n,x,False,v,19 if mib<1 else 11,2 if mib<1 else 1)
