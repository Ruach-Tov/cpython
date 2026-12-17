"""Proof-directed choice for Weave exact integer polynomial plans.

Inputs are independent bounded arithmetic progressions. Each value is
congruent to lo modulo step. A singleton has internal modulus zero.
"""
from dataclasses import dataclass
from itertools import product
from math import gcd

import expression_graph as graph

MIN, MAX = -(1 << 63), (1 << 63)-1
NATIVE, UNKNOWN, SPILL = 'native','unknown','promote'
POS, NEG, PZ, NZ = '+','-','+0','-0'


@dataclass(frozen=True,slots=True)
class Domain:
    lo: int
    hi: int
    step: int = 1
    negative_zero: bool = False

    def __post_init__(self):
        if (any(type(x) is not int for x in (self.lo,self.hi,self.step))
                or type(self.negative_zero) is not bool or self.step<=0
                or not MIN <= self.lo <= self.hi <= MAX
                or (self.hi-self.lo)%self.step):
            raise ValueError('expected signed 64-bit endpoints on one progression')

    def accepts(self,text):
        if type(text) is not str or not 0<len(text)<=20 or not text.isascii():
            return False
        if text=='-0':
            n = 0
            if not self.negative_zero:
                return False
        else:
            if not text.removeprefix('-').isdigit():
                return False
            n = int(text)
            if str(n)!=text or (not n and self.negative_zero):
                return False
        return self.lo<=n<=self.hi and (n-self.lo)%self.step==0


def possible(lo,hi,r,m):
    return lo<=0<=hi and (r==0 if not m else r%m==0)


@dataclass(frozen=True,slots=True)
class Fact:
    lo: int
    hi: int
    residue: int
    modulus: int
    zeros: frozenset
    status: str

    @property
    def signs(self):
        return self.zeros | ({NEG} if self.lo<0 else set()) | ({POS} if self.hi>0 else set())

    @property
    def nonzero(self):
        return not self.zeros

    @property
    def multiple(self):
        return gcd(self.residue,self.modulus)

    @property
    def scale(self):
        # All-zero values normalize to exponent zero.
        d = self.multiple
        k = 0
        while d and d%10==0:
            d //= 10
            k += 1
        return k

    @classmethod
    def field(cls,d):
        m = d.step if d.lo!=d.hi else 0
        z = {NZ if d.negative_zero else PZ} if possible(d.lo,d.hi,d.lo,m) else set()
        return cls(d.lo,d.hi,d.lo,m,frozenset(z),NATIVE)

    def combine(self,op,b):
        a = self
        if op=='ADD':
            lo,hi = a.lo+b.lo,a.hi+b.hi
            r,m = a.residue+b.residue,gcd(a.modulus,b.modulus)
        elif op=='MUL':
            ends = [x*y for x,y in product((a.lo,a.hi),(b.lo,b.hi))]
            lo,hi = min(ends),max(ends)
            r = a.residue*b.residue
            m = gcd(a.residue*b.modulus,b.residue*a.modulus,a.modulus*b.modulus)
        else:
            raise ValueError('only addition and multiplication are supported')
        z = set()
        if possible(lo,hi,r,m):
            for x,y in product(a.signs,b.signs):
                if op=='MUL':
                    if x in (PZ,NZ) or y in (PZ,NZ):
                        z.add(NZ if (x[0]!=y[0]) else PZ)
                elif x in (PZ,NZ) and y in (PZ,NZ):
                    z.add(NZ if x==y==NZ else PZ)
                elif {x,y} == {NEG,POS}:
                    z.add(PZ)
        f = Fact(lo,hi,r,m,frozenset(z),UNKNOWN)
        # Does every normalized coefficient fit? Can any input even
        # supply another trailing zero beyond the guaranteed scale?
        unit = 10**f.scale
        fits = MIN*unit<=lo and hi<=MAX*unit
        too_large = lo>MAX*unit or hi<MIN*unit
        extra_impossible = r%gcd(m,unit*10)!=0
        # A nonzero integer at or above 10**20 could have a decimal
        # exponent outside the native alignment budget. Zero bypasses it.
        align = (op!='ADD' or max(-a.lo,a.hi,-b.lo,b.hi)<10**20
                 or a.lo==a.hi==0 or b.lo==b.hi==0)
        if SPILL in (a.status,b.status) or (too_large and extra_impossible):
            status = SPILL
        elif a.status==b.status==NATIVE and fits and align:
            status = NATIVE
        else:
            status = UNKNOWN
        return Fact(lo,hi,r,m,frozenset(z),status)


def analyze(plan,domains):
    """Return a canonical polynomial and facts for each ordered graph node."""
    if plan.policy!='exact' or not plan.native_spec:
        raise ValueError('requires a native exact plan')
    dag = graph.Graph.build(plan.code)
    facts,polys = [],[]
    if len(plan.code)>31:
        raise ValueError('proof word budget exceeded')
    for op,*args in dag.nodes:
        if op=='FLOAT':
            d = domains[args[0]]
            if type(d) is not Domain:
                raise TypeError('expected a Domain')
            f = Fact.field(d)
            poly = ((args[0],),)
        else:
            i,j = args
            f = facts[i].combine(op,facts[j])
            # Preserve duplicate monomials. Limit distribution before allocating.
            a,b = polys[i],polys[j]
            if (len(a)+len(b) if op=='ADD' else len(a)*len(b))>256:
                raise ValueError('polynomial budget exceeded')
            poly = tuple(sorted(a+b if op=='ADD' else
                                (tuple(sorted(x+y)) for x,y in product(a,b))))
        polys.append(poly)
        facts.append(f)
    return polys[-1],tuple(facts)


@dataclass(frozen=True,slots=True)
class Choice:
    original: object
    candidate: object
    guards: tuple
    before: tuple
    after: tuple
    safe: bool
    selected: bool

    def explain(self):
        lines = []
        for label,path in [('original',self.before),('candidate',self.after)]:
            for i,f in enumerate(path):
                lines.append(f'{label} {i:02} [{f.lo},{f.hi}] scale>={f.scale} '
                             f'zero={sorted(f.zeros)} {f.status}')
        return '\n'.join(lines+[f'equivalent={self.safe} selected={self.selected}'])

    def bind(self, *, burst=None):
        """Bind once. None guards every row, 0 only on promotion,
        "fused" forces a proved native candidate with validated operands.
        "two_pass" keeps dictionary lookup as a control. "auto" adapts. Positive values set a fixed early-check count.
        Controls -1 and -3 force direct original and direct guarded calls.
        """
        if not self.selected and not (burst in ("fused","two_pass") and self.safe
                                      and self.after[-1].status==NATIVE):
            return self.original
        import struct
        import _numeric_guard
        keys = tuple(k for k,_ in self.guards)
        bounds = b''.join(struct.pack('=qqQ?',d.lo,d.hi,
                          1 if d.lo==d.hi else d.step,d.negative_zero)
                          for _,d in self.guards)
        if burst is not None:
            import _numeric_adaptive
            if burst in ("fused","two_pass"):
                words,names,sink = self.candidate.native_spec
                code = bytearray(words)
                for pc in range(0,len(code),2):
                    if code[pc] & 127 == 0:
                        code[pc+1] = keys.index(names[code[pc+1]])
                return _numeric_adaptive.make(self.original,self.candidate,keys,bounds,
                    self.original.native_spec,(bytes(code),keys,sink),-5 if burst=="fused" else -6)
            if burst == "auto":
                burst = -2
            return _numeric_adaptive.make(self.original,self.candidate,keys,bounds,
                                          self.original.native_spec,
                                          self.candidate.native_spec,burst)
        return _numeric_guard.make(self.original,self.candidate,keys,bounds)

    def __call__(self,row):
        if self.selected and type(row) is dict and len(row)==len(self.guards):
            # A private snapshot prevents mutation between Python guards
            # and native use. Reject custom keys before probing names.
            snap = row.copy()
            if (all(type(k) is str for k in snap) and
                    all(d.accepts(snap.get(k)) for k,d in self.guards)):
                return self.candidate(snap)
        return self.original(row)


def prove(source,alternative,domains,*,destination='str'):
    """Compare a proposed rewrite. Preserve all resource and input guards."""
    domains = dict(domains)
    a,b = (graph.compile_numeric(s,policy='exact',destination=destination)
           for s in (source,alternative))
    return _prove_compiled(a, b, domains)


def _prove_compiled(a, b, domains):
    """Rebuild both polynomials using the two already parsed exact plans."""
    if a.destination != b.destination:
        raise ValueError('different destinations')
    destination = a.destination
    p,x = analyze(a,domains)
    q,y = analyze(b,domains)
    if p!=q:
        raise ValueError('distinct formal polynomials')
    keys = tuple(dict.fromkeys(k for op,k in a.code if op=='FLOAT'))
    # Equal polynomials over this grammar contain the same fields.
    guards = tuple((k,domains[k]) for k in keys)
    safe = destination=='rational' or len(x[-1].zeros|y[-1].zeros)<=1
    selected = safe and x[-1].status!=NATIVE and y[-1].status==NATIVE
    return Choice(a,b,guards,x,y,safe,selected)


def optimize(source,domains,*,destination='str'):
    """Opt-in bounded discovery. Return the original graph on inconclusive search."""
    original = graph.compile_numeric(source,policy='exact',destination=destination)
    if not original.native_spec or len(original.code)>31:
        return original
    from equality_lab import explore
    try:
        dag = graph.Graph.build(original.code)
        forms,_,_,_ = explore(dag)
        for form in forms:
            choice = prove(source,form,domains,destination=destination)
            if choice.selected:
                return choice
    except (OverflowError,ValueError,KeyError):
        # Unsupported grammars, proof budgets or incomplete domains.
        pass
    return original
