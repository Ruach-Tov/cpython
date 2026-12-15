"""Guarded local identities for the experimental exact evaluator."""
from progressive import numeric_plan as original
import sys

# Opcodes in algebra.patch. Keep original PC offsets for rational resumption.
KEEP_NONZERO, KEEP_SUM, SELF_ONE, SELF_ZERO = range(5, 9)
CANCEL = {('DIV','MUL'): KEEP_NONZERO, ('MUL','DIV'): KEEP_NONZERO,
          ('ADD','SUB'): KEEP_SUM, ('SUB','ADD'): KEEP_SUM}
SELF = {'DIV': SELF_ONE, 'SUB': SELF_ZERO}
NAMES = ('KEEP_NONZERO','KEEP_SUM','SELF_ONE','SELF_ZERO')


def rewrites(code):
    """Match postfix suffixes. The left subtree of cancellation can be arbitrary."""
    i = 0
    while i < len(code):
        if code[i][0] == 'FLOAT':
            if i+3 < len(code) and code[i] == code[i+2]:
                op = CANCEL.get((code[i+1][0], code[i+3][0]))
                if op is not None:
                    yield i+1, op
                    i += 4
                    continue
            if i+2 < len(code) and code[i] == code[i+1]:
                op = SELF.get(code[i+2][0])
                if op is not None:
                    yield i+1, op
                    i += 3
                    continue
        i += 1


def compile_numeric(source, *, policy=None, destination='str'):
    plan = original.compile_numeric(source,policy=policy,destination=destination)
    if plan.policy != 'exact' or not plan.native_spec or not sys._is_gil_enabled():
        return plan
    words, keys, sink = plan.native_spec
    changes = list(rewrites(plan.code))
    if not changes:
        return plan
    from algebra_native import numeric_plan as engine
    patched = bytearray(words)
    for pc,op in changes:
        patched[2*pc:2*pc+2] = bytes((op,0))
    # The original program is still used by reference() and _resume().
    return engine.Numeric(plan.code,plan.policy,destination,plan.demand,
                          (bytes(patched),keys,sink))


def explain(plan):
    lines = [plan.explain()]
    if plan.native_spec:
        for pc,op in enumerate(plan.native_spec[0][::2]):
            if op >= KEEP_NONZERO:
                lines.append(f'  {pc:02}  {NAMES[op-KEEP_NONZERO]}  {plan.code[pc-1][1]}')
    return '\n'.join(lines)
