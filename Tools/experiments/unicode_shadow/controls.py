import sys
probe=sys._str_life
def run(kind,a,b):
    s=a+b
    if kind=='live':return s
    if kind=='hash':hash(s)
    if kind=='encode':s.encode()
    if kind=='index':s[0]
    if kind=='len':len(s)
    if kind=='slice':s[1:];return
    if kind=='dead':return
    if kind=='alias':return ''.join([s])
    if kind=='repeat':s*3;return
    if kind=='join':''.join((s,'🐈'));return
    if kind=='reuse':s+b;s+b;return
    s+b
for k in ['dead','live','alias','len','hash','encode','index','slice','repeat','join','reuse']:
    probe(True)
    value=run(k,'abc','def')
    n,nb,miss,rows=probe(False)
    assert not miss and sum(r[5] for r in rows)==n
    # Identify the original six-byte result even when another concat follows.
    tracked=[r for r in rows if r[0]==0 and r[-1]==6]
    assert len(tracked)==1,(k,rows)
    assert tracked[0][1:4]==(2 if k in ('live','alias') else 0,
                             int(k not in ('dead','live','alias')),
                             int(k in ('hash','encode','index'))),(k,rows)
    del value
print("11 lifecycle controls passed")
