"""Opt-in three-way scheduling for stable batches of integer polynomial data."""
from dataclasses import dataclass
from struct import pack

import _numeric_guard
from cost_plan import engine, graph, Domain, search
from numeric_prover import prove, NATIVE


@dataclass
class Decision:
    tier: str = 'direct'
    reason: str = 'short batch'
    samples: int = 0
    accepted: int = 0
    promotions: int = 0
    budget_ns: int = 0
    forecast_ns: int = 0
    expression: str = ''


def direct(p):
    return engine.make(p,None,(),b'',p.native_spec,None,-1)


def encode(p,fields):
    # Identity needs no polynomial search. LOAD indices already match the keys.
    keys = p.native_spec[1]
    bounds = b''.join(pack('=qqQ?',d.lo,d.hi,1 if d.lo==d.hi else d.step,
                           d.negative_zero) for d in (fields[k] for k in keys))
    return bounds


def same(p,fields):
    return engine.make(p,p,p.native_spec[1],encode(p,fields),p.native_spec,p.native_spec,-5)


def alternative(source,fields,p):
    r = search(source,fields,destination=p.destination)
    if r.selected:
        return r.plan.bind(burst='fused'),r.selected
    if r.candidates:
        # Native-to-native substitution still requires a full equivalence proof.
        q = prove(source,r.candidates[0],fields,destination=p.destination)
        if (q.safe and q.after[-1].status==NATIVE and
                len(q.candidate.code)<len(p.code)):
            return q.bind(burst='fused'),r.candidates[0]
    return None,''


def choose(source,domains,rows,*,destination='str'):
    """Return a callable and decision. Predictions never authorize a substitution."""
    p = graph.compile_numeric(source,policy='exact',destination=destination)
    return _choose(p, source, domains, rows)


def _choose(p, source, domains, rows, history=None):
    note = Decision()
    words = len(p.code)
    if (not p.native_spec or words>31 or
            any(op not in ('FLOAT','ADD','MUL') for op,_ in p.code)):
        note.tier,note.reason = 'original','unsupported'
        return p,note
    if type(rows) not in (list,tuple) or len(rows)<(8 if history is not None else 96):
        return direct(p),note
    keys = p.native_spec[1]
    if type(domains) is not dict or any(type(domains.get(k)) is not Domain for k in keys):
        note.reason = 'missing domains'
        return direct(p),note
    fields = {k:domains[k] for k in keys}
    n = len(rows)
    note.samples = 8 if n<1024 else 16
    bounds = encode(p,fields)
    probe = _numeric_guard.make(lambda row:None,p.probe,keys,bounds)
    # Jitter within strata so regular input patterns are less likely to alias.
    for i in range(note.samples):
        row = rows[(16*i+((7*i+3)%16))*n//(16*note.samples)]
        result = probe(row)
        if result is not None:
            note.accepted += 1
            note.promotions += result[0]=='promote'
    note.budget_ns = 15000*words**2
    # Estimate excess cost from observed promotion frequency, reserving a
    # sample against error. A repeated operand can also reward reassociation.
    repeated = (words+1)//2-len(keys)
    spill = max(0,note.promotions-1)*min(40000,2000*words)
    arithmetic = 6*repeated*note.accepted if repeated>=2 else 0
    note.forecast_ns = n*(spill+arithmetic)//note.samples
    if history is not None:
        fn = history.select(note, n)
        if fn is not None:
            return fn,note
    elif note.forecast_ns>note.budget_ns:
        fn,text = alternative(source,fields,p)
        if fn is not None:
            note.tier,note.reason,note.expression = 'rewrite','promotion' if spill else 'reuse',text
            return fn,note
        note.reason = 'search declined'
    else:
        note.reason = 'below search budget'
    # Fusing a promoting original can replay the native prefix on fallback.
    if n>=384 and note.accepted*8>=note.samples*7 and not note.promotions:
        note.tier = 'fused'
        return engine.make(p,p,keys,bounds,p.native_spec,p.native_spec,-5),note
    return direct(p),note


def batch(source,domains,rows,*,destination='str',report=None):
    fn,note = choose(source,domains,rows,destination=destination)
    if report is not None:
        report.append(note)
    return list(map(fn,rows))
