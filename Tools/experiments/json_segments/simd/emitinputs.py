"""Same float distributions as widthbench8.py."""
import math,array,random

def payload(k,n):
    r=random.Random(19)
    if k=='random':return [r.random()*100 for _ in range(n)]
    if k=='whole':return [float(i) for i in range(n)]
    if k=='eighths':return [i*.125 for i in range(n)]
    if k=='cents':return [i/100 for i in range(n)]
    if k=='repeat':return [math.pi]*n
    if k=='binary':return list(array.array('d',r.randbytes(n*8)))
    if k=='scientific':return [r.random()*1e-100 for i in range(n)]
    if k=='mixed':return [r.random() if i%2 else i*.125 for i in range(n)]
    if k=='rows':return [[r.random() for _ in range(64)] for i in range(n//64)]
    if k=='records':return [{'i':i,'x':r.random()} for i in range(n//8)]
    raise ValueError(k)
