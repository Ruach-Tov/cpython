"""Independent state enumeration and runtime witnesses."""
from collections import Counter, deque
import random
import unittest

import _properties as p
from pack_cases import reference, rules


def witnesses(sets):
    full = (1 << len(sets))-1
    masks = {full:''}
    todo = deque([full])
    while todo:
        state = todo.popleft()
        for ch in sorted(set().union(*sets)):
            new = state
            for i,rule in enumerate(sets):
                if ch in rule:
                    new &= ~(1<<i)
            if new not in masks:
                masks[new] = masks[state]+ch
                todo.append(new)
    return masks


def action(sets,mask):
    effects = {}
    for i,s in enumerate(sets):
        if mask & (1<<i):
            for c in s:
                effects.setdefault(ord(c),set()).add(i)
    if not effects:
        return ('done',0,0)
    a,b = min(effects),max(effects)
    kind = 'packed'
    if len(effects)==1:
        kind = 'byte'
    elif len(effects)==2:
        kind = 'pair'
    elif len(effects)==b-a+1 and all(v==effects[a] for v in effects.values()):
        kind = 'range'
    return (kind,a,b)


class Dispatch(unittest.TestCase):
    def test_quiet_suffix(self):
        for sets,trigger in [(rules,'=:'), ((*rules[:4],'0123456789'),'5')]:
            fn = p.pack(tuple(map(p.policy,sets)),'dispatch')
            for offset in (575,576,577,1599,1600,1601,4095):
                text = ('"\x1b\t%').ljust(offset,'a') + trigger + 'a'*4096
                for fields in ((text,), (text,'a')):
                    self.assertEqual(fn(' ',fields),reference(' ',fields,sets))

    def test_batch_edges(self):
        # Trigger a transition around 64-byte and 1024-byte checkpoints,
        # including multiple different events in the same accumulated block.
        for offset in (63,64,65,1023,1024,1087,1088,1089,2111,2112):
            for after in ('=:', '::', 'é=', 'éé'):
                s = 'a'*offset + '"\x1b\t%' + 'a'*128 + after + 'é'*2047
                for fields in ((s,), (s,'b'), ('é',s)):
                    fn = p.pack(tuple(map(p.policy,rules)),'dispatch')
                    self.assertEqual(fn('',fields),reference('',fields,rules))

    def verify(self,sets,exercise=False):
        fn = p.pack(tuple(map(p.policy,sets)),'dispatch')
        states = p.states(fn)
        self.assertEqual(len(states),1<<len(sets))
        paths = witnesses(sets)
        for mask,desc in enumerate(states):
            if mask not in paths:
                self.assertEqual(desc,('unreachable',0,0))
                continue
            self.assertEqual(desc,action(sets,mask))
            if exercise:
                prefix = paths[mask]
                # Latin-1 padding produces no ASCII events. Reach each state
                # exactly at a vector boundary before challenging its kernel.
                for suffix in ('',chr(desc[1]),chr(desc[2]),'=:','7','\x80','\xff'):
                    text = prefix.ljust(64,'é')+'ÿ'*64+suffix+'é'*2049
                    for fields in ((text,), (text,'ÿ')):
                        self.assertEqual(fn('',fields), reference('',fields,sets))
        return Counter(d[0] for d in states)

    def test_standard(self):
        self.assertEqual(self.verify(rules,True),
                         Counter(packed=144,unreachable=96,pair=10,byte=5,done=1))
        self.assertEqual(self.verify(rules[:4],True)['unreachable'],4)

    def test_exhaustive_and_overlapping(self):
        self.verify(tuple('abcdefgh'),True)
        self.verify(('xy','yz','xz'),True)
        self.verify(('a','b','ab'),True)
        self.verify(('', '', 'a', 'a', 'b'),True)
        self.verify(('0123456789',)*3,True)
        self.verify((''.join(map(chr,range(128))),),True)
        self.verify(('abc','b'),True)  # contiguous union, nonuniform effects
        self.verify(('\0\1\2','}~\x7f'),True)
        self.verify((*rules[:4],'0123456789'),True)

    def test_every_byte(self):
        for sets in [('0123456789',),('abc','b'),('= ',':'),('a','b'),
                     ('\x7d\x7e\x7f',),('\0\1\2',), ('',)]:
            fn = p.pack(tuple(map(p.policy,sets)),'dispatch')
            for c in range(256):
                s = 'ÿ'*128 + chr(c)+'ÿ'*2048
                self.assertEqual(fn('',(s,'ÿ')),reference('',(s,'ÿ'),sets))

    def test_random(self):
        rng = random.Random(733)
        for _ in range(100):
            sets = tuple(''.join(rng.choices('abcdxyz',k=rng.randrange(9)))
                         for _ in range(rng.randrange(1,9)))
            self.verify(sets)

    def test_introspection(self):
        with self.assertRaises(TypeError):
            p.states(len)
        with self.assertRaises(ValueError):
            p.states(p.pack((p.policy('abc'),)))
