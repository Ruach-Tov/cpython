"""Freeze independent synthetic shapes, row order and value oracles."""
from random import Random
from numeric_prover import Domain


def held():
    rng = Random(53172)
    # Calibration in integer instrument units.
    s = 'float(gain)*float(value)+float(offset)'
    d = dict(gain=Domain(1,12), value=Domain(1,9999), offset=Domain(-500,500))
    rows = [dict(value=str(rng.randint(1,9999)),offset=str(rng.randint(-500,500)),
                 gain=str(rng.randint(1,12))) for _ in range(8192)]
    def calibration(gain,value,offset):
        return gain*value+offset
    yield 'tiny',s,d,rows[:24],calibration
    yield 'calibration',s,d,rows,calibration
    yield 'format drift',s,d,[dict(r,value='+'+r['value']) if i%3 else r
                              for i,r in enumerate(rows)],calibration
    # Signed residual in a scaled weighted sum.
    s = 'float(w)*float(x)+float(y)*float(w)+float(bias)'
    d = dict(w=Domain(10**16+1,10**16+1),x=Domain(9910,10090),
             y=Domain(-10090,-9910),bias=Domain(1,999))
    rows = [dict(w=str(10**16+1),x=str(rng.randint(9910,10090)),
                 y=str(rng.randint(-10090,-9910)),bias=str(rng.randint(1,999)))
            for _ in range(1024)]
    simple = [dict(r,x='10000',y='-10000') for r in rows]
    def residual(w,x,y,bias):
        return (x+y)*w+bias
    yield 'residual',s,d,rows,residual
    yield 'front burst',s,d,rows[:40]+simple[40:],residual
    yield 'late burst',s,d,simple[:600]+rows[600:],residual
    yield 'rare',s,d,[r if i%29==0 else simple[i] for i,r in enumerate(rows)],residual
    # Expanded two-dimensional interpolation on a fixed integer grid.
    s = 'float(a)*float(x)*float(y)+float(b)*float(x)*float(v)+float(c)*float(u)*float(y)+float(d)*float(u)*float(v)'
    d = {k:Domain(1,256) for k in 'abcdxyuv'}
    rows = [{k:str(rng.randint(1,256)) for k in d} for _ in range(16384)]
    yield 'bilinear',s,d,rows,lambda a,b,c,d,x,y,u,v:x*(a*y+b*v)+u*(c*y+d*v)
