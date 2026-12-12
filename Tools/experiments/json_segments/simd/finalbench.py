from elbows import *
v={k:(load('./'+k+'.so'),0,0) for k in sys.argv[1:]}
inputs=random.Random(95)
for n in (4096,128):
 for k in ('none','first','middle','last','every256','every32','quarter','all','latin','clean'):
  x=[]
  for i in range(524288//n):
   head=str(i).zfill(4)
   q=bytearray(inputs.choices(b'a\n',k=n))
   q[:4]=head.encode()
   if k=='first':q[4]=0
   if k=='middle':q[n//2]=0
   if k=='last':q[-1]=0
   if k.startswith('every'):
    for j in range(4,n,int(k[5:])):q[j]=0
   if k=='quarter':q[4:]=bytes(inputs.choices(b'ax\x00\n',k=n-4))
   if k=='latin':q[4:]=bytes(inputs.choices(b'\xe9\x7f\nxyz',k=n-4))
   if k=='all':q[4:]=bytes(n-4)
   if k=='clean':q[4:]=b'a'*(n-4)
   x.append(q.decode('latin1'))
  for a in (False,True):measure(k,n,x,a,v,21,2 if k!='all' else 1)
