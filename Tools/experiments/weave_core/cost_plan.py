"""Opt-in dynamic search for sized batches of exact integer rows."""
from dataclasses import dataclass
from struct import pack
from time import thread_time_ns

import _numeric_adaptive as engine
import expression_graph as graph
from bounded_egraph import search
from numeric_prover import Domain


@dataclass
class Decision:
    reason: str = 'original'
    observed: int = 0
    eligible: int = 0
    misses: int = 0
    forecast_ns: int = 0
    budget_ns: int = 0
    search_ns: int = 0
    selected: str = ''
    probes: int = 0
    vetoes: int = 0


def future_hits(original, fields, rows, start):
    """Stratified sample of exact builtins only. Never run a continuation."""
    count = 0
    for slot in range(2,64,4):
        row = rows[start+(len(rows)-start)*slot//64]
        if (type(row) is dict and len(row)==len(fields)
                and all(type(k) is str for k in row)
                and all(d.accepts(row.get(k)) for k,d in fields.items())
                and original.probe(row)[0]=='promote'):
            count += 1
    return count


def batch(source, domains, rows, *, destination='str', report=None, cautious=True, lookahead=True):
    """Compile and run once. Caller supplies stable, unmodified input batches."""
    original = graph.compile_numeric(source,policy='exact',destination=destination)
    note = Decision()
    if report is not None:
        report.append(note)
    if (type(rows) not in (list,tuple) or len(rows)<64 or not original.native_spec
            or len(original.code)>31 or not all(op in ('FLOAT','ADD','MUL')
                                                for op,_ in original.code)):
        return list(map(original,rows))
    keys = tuple(dict.fromkeys(k for op,k in original.code if op=='FLOAT'))
    if type(domains) is not dict or any(type(domains.get(k)) is not Domain for k in keys):
        return list(map(original,rows))
    fields = {k:domains[k] for k in keys}
    bounds = b''.join(pack('=qqQ?',d.lo,d.hi,1 if d.lo==d.hi else d.step,
                           d.negative_zero) for d in fields.values())
    # Observe real, in-domain promotions. Resume from the original stack.
    watch = engine.make(original,None,keys,bounds,original.native_spec,None,-4)
    n = len(rows)
    # Rough development-host estimates. They affect scheduling only.
    note.budget_ns = 20000 * len(original.code)**2
    note.reason = 'observe'
    out = []
    width = 8
    previous = 0
    credit = 0
    next_probe = 0
    while len(out)<n:
        start = len(out)
        chunk = rows[start:start+width]
        t = thread_time_ns()
        out.extend(map(watch,chunk))
        elapsed = thread_time_ns()-t
        stats = engine.stats(watch)
        hits = stats['eligible']-note.eligible
        misses = stats['missed']-note.misses
        note.observed = len(out)
        note.eligible = stats['eligible']
        note.misses = stats['missed']
        remaining = n-len(out)
        if not remaining:
            break
        # Subtract a native per-row allowance. Discount misses, cap noisy
        # outliers and require evidence from two adjacent windows.
        excess = max(0,elapsed-700*len(chunk))
        gain = min(50000*hits,excess*hits//max(1,hits+misses))//len(chunk)
        note.forecast_ns = min(previous,gain)*remaining
        # Bound speculative spending relative to recent eligible work.
        # A quiet window erases stale credit. Original policy for comparison.
        credit = credit+gain*len(chunk) if hits else 0
        if (note.forecast_ns > note.budget_ns and
                (not cautious or credit*6 >= note.budget_ns)):
            if lookahead and remaining>=64:
                if len(out)<next_probe:
                    previous = gain
                    continue
                count = future_hits(original,fields,rows,len(out))
                note.probes += 16
                # Reserve one hit against sampling error.
                if note.forecast_ns*(count-1) <= 16*note.budget_ns:
                    note.vetoes += 1
                    next_probe = len(out)+max(64,remaining//4)
                    previous = gain
                    continue
            t = thread_time_ns()
            result = search(source,fields,destination=destination,skip_native=True)
            run = result.plan.bind(burst='auto') if result.selected else original
            note.search_ns = thread_time_ns()-t
            note.reason = 'selected' if result.selected else 'declined'
            note.selected = result.selected
            out.extend(map(run,rows[len(out):]))
            break
        previous = gain
        width = 8 if hits else min(64 if cautious else 256,width*2)
    return out
