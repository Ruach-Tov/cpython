"""Intern ordered expressions. Lower maximal repeated subtrees in source order."""
from dataclasses import dataclass
import sys
import algebra

SAVE = 128
REUSE = 9
LIMIT = 32


@dataclass(frozen=True)
class Graph:
    nodes: tuple
    ids: tuple
    starts: tuple

    @classmethod
    def build(cls,code):
        intern,ids,starts,stack = {},[],[],[]
        for pc,(op,key) in enumerate(code):
            if op=='FLOAT':
                node = (op,key)
                start = pc
            else:
                b,a = stack.pop(),stack.pop()
                node = (op,ids[a],ids[b])
                start = starts[a]
            ids.append(intern.setdefault(node,len(intern)))
            starts.append(start)
            stack.append(pc)
        return cls(tuple(intern),tuple(ids),tuple(starts))

    def schedule(self):
        # At a common start, prefer the longest expression already available.
        first,uses = {},{}
        for end,node in enumerate(self.ids):
            source = first.setdefault(node,end)
            if source != end:
                uses[self.starts[end]] = source,end
        pc = 0
        slots = {}
        while pc < len(self.ids):
            if pc in uses:
                source,end = uses[pc]
                if source in slots or len(slots)<LIMIT:
                    slot = slots.setdefault(source,len(slots))
                    yield source,slot,pc,end
                    pc = end+1
                    continue
            pc += 1


class _GraphNumeric(algebra.original.Numeric):
    """Share Python continuations with the base evaluator, switch native loops."""
    __slots__ = ()

    def __call__(self, row):
        return self._run(self, row, self.native_spec, False)

    def probe(self, row):
        return self._run(self, row, self.native_spec, True)


def compile_numeric(source, *, policy=None, destination='str'):
    plan = algebra.compile_numeric(source,policy=policy,destination=destination)
    if (plan.policy!='exact' or not plan.native_spec or not sys._is_gil_enabled()
            or type(plan) is not algebra.original.Numeric):
        return plan  # Keep existing cancellation plans intact.
    words,keys,sink = plan.native_spec
    if len(keys)*2-1 == len(plan.code):
        return plan
    dag = Graph.build(plan.code)
    patched = bytearray(words)
    schedule = list(dag.schedule())
    saves = {origin:slot for origin,slot,_,_ in schedule}
    if not saves:
        return plan
    # The evaluator appends saved values in completion order.
    order = {saves[pc]:i for i,pc in enumerate(sorted(saves))}
    for origin,slot,start,end in schedule:
        patched[2*origin] |= SAVE
        patched[2*start:2*start+2] = bytes([REUSE+order[slot],end-start])
    if not hasattr(_GraphNumeric, '_run'):
        from graph_native import _weave_decimal
        _GraphNumeric._run = staticmethod(_weave_decimal.run)
    return _GraphNumeric(plan.code,plan.policy,destination,plan.demand,
                          (bytes(patched),keys,sink))


def explain(plan):
    dag = Graph.build(plan.code)
    lines = [f'{len(plan.code)} words, {len(dag.nodes)} distinct ordered nodes']
    if not plan.native_spec or type(plan) is not _GraphNumeric:
        return '\n'.join(lines+[algebra.explain(plan)])
    words = plan.native_spec[0]
    pc = slot = 0
    while pc<len(plan.code):
        op,arg = words[2*pc:2*pc+2]
        if REUSE <= op < REUSE+LIMIT:
            lines.append(f'{pc:02}  reuse {op-REUSE}, skip {arg} words')
            pc += arg+1
            continue
        line = f'{pc:02}  '+ ' '.join(plan.code[pc]).strip()
        if op & SAVE:
            line += f'  save {slot}'
            slot += 1
        lines.append(line)
        pc += 1
    return '\n'.join(lines)
