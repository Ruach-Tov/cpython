"""Blocking descriptor only, with exclusive access for the entire message."""
import os
from check import load
from utf8check import encode
m=load('gather')
def parts(x):
    v=m.try_gather(x)
    return v if v is not None else [encode(x)]

def write_all(fd,v,writev=os.writev):
    # A short write may stop inside any span. Keep each exporter alive.
    while v:
        n=writev(fd,v)
        if n<=0:raise OSError('writev made no progress')
        i=0
        while i<len(v) and n>=len(v[i]):
            n-=len(v[i])
            i+=1
        v=v[i:]
        if n:
            v[0]=memoryview(v[0])[n:]
