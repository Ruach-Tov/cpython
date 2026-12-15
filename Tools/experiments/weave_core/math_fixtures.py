"""Deterministic training and held-out kernels. Inputs are decimal strings."""
from random import Random
from string import ascii_lowercase

# Names, expression templates, independent exact answers. One-letter operands
# only. All kernels produce text except the model input and symbolic consumer.
CASES = (
    ('mortgage', 'p*r+(p-(m-p*r))*r', lambda p,r,m: r*(2*p-m+p*r)),
    ('ledger', '(q*p-d)+(q*p-d)*t', lambda q,p,d,t: (1+t)*(q*p-d)),
    ('unit conversion', '(x-b)*n/d', lambda x,b,n,d: (n*x-n*b)/d),
    ('polynomial', 'a*x*x*x+b*x*x+c*x+d', lambda a,x,b,c,d: ((a*x+b)*x+c)*x+d),
    ('variance', '(a-m)*(a-m)+(b-m)*(b-m)', lambda a,m,b: a*a+b*b+2*m*(m-a-b)),
    ('Gaussian step', '(b-a/p*c)+(d-a/p*e)', lambda b,a,p,c,d,e: b+d-a*(c+e)/p),
    ('invoice control', 'p*q+d', lambda p,q,d: d+q*p),
)
HOLDOUT = (
    ('Bareiss 3x3', '((a*e-d*b)*(a*i-g*c)-(a*f-d*c)*(a*h-g*b))/a',
     lambda a,e,d,b,i,g,c,f,h: a*(e*i-f*h)-b*(d*i-f*g)+c*(d*h-e*g)),
    ('model feature', '((x-m)/s)*((x-m)/s)+w', lambda x,m,s,w: (x-m)**2/s**2+w),
    ('symbolic coefficient', '(a/b+c)*(a/b+c)', lambda a,b,c: (a+b*c)**2/b**2),
    ('weighted mean', '(x*a+y*b)/(a+b)', lambda x,a,y,b: y+(x-y)*a/(a+b)),
    ('precision control', 'a*d-b*c', lambda a,d,b,c: a*d-c*b),
)


def fixtures(held=False, count=512):
    rng = Random(83881 if held else 4909)
    for name,formula,oracle in HOLDOUT if held else CASES:
        names = tuple(dict.fromkeys(c for c in formula if c in ascii_lowercase))
        expr = ''.join(f'float({c})' if c in names else c for c in formula)
        sink = {'symbolic coefficient':'rational','model feature':'float32'}.get(name,'str')
        rows = []
        for i in range(count):
            row = {k:str(rng.randint(1,99)) for k in names}
            if name == 'mortgage':
                row.update(p=str(100000+100*i),r='0.00375',m='1700.25')
            elif name == 'ledger':
                row.update(p=f'{i%90}.95',d='0.20',t='0.075')
            elif name == 'unit conversion':
                row.update(b='32',n='5',d='9')
            elif name == 'model feature':
                row.update(s=str(2**(i%8)),m='0.125')
            elif name == 'precision control':
                row.update(a='10000000000000001',b='10000000000000000',c='1',d='1')
            rows.append(row)
        yield name,expr,sink,rows,names,oracle
