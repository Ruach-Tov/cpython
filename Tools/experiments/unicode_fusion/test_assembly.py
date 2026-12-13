import sys, random
import direct, stable
from adaptive import pretty, render, reference, singleton, assemble
from fusion import PrettyPrinter, _stock

rng = random.Random(924)
def check(source, table):
    expected = reference(source, table)
    result = render(source, table)
    assert type(result) is str and result == expected
    assert direct.read(result) == expected
    try:
        data = expected.encode()
    except UnicodeEncodeError as error:
        try:
            render(source, table, True)
        except UnicodeEncodeError as actual:
            assert error.args == actual.args
        else:
            raise AssertionError("accepted surrogate")
    else:
        assert stable.read(result) == expected
        actual = render(source, table, True)
        assert type(actual) is bytes and actual == data

chars = list(" '&<>\"ab") + list(map(chr, [0,127,128,255,256,2047,2048,0xd7ff,
                                           0xd800,0xdfff,0xe000,65535,65536,0x10ffff]))
for i in range(2500):
    words = [''.join(rng.choices(chars,k=rng.randrange(33))) for _ in range(rng.randrange(24))]
    check(words, False)
    check(tuple((rng.choice([-sys.maxsize-1,sys.maxsize,0,10,-1]), w) for w in words), True)

for s in ['', 'a','[]','🐈ascii🐈','☀é☀','🐈☀🐈','\ud800x\udaff']:
    check([s], False)
    assert assemble([s],False,True) == s[1:-1].encode()

class X(str):
    pass
check([X('hi')],False)
check([(2**150,'<&')],True)
check([(-2,X('abc'))],True)
assert render(iter(['[a]','[b]'])) == 'ab'
assert render(iter([(3,'&')]), True) == reference([(3,'&')],True)

p = PrettyPrinter()
for key in ['a','🐈',1,False,None,1.5]:
    for value in [5,False,None,1.2,2**500,'🐈','\0','\ud800']:
        x = {key:value}
        assert singleton(x) == _stock(p,x,{},None,0)
        assert pretty(p,x,{},None,0) == _stock(p,x,{},None,0)
        assert pretty(p,x,{id(x):1},None,1) == _stock(p,x,{id(x):1},None,1)
        assert pretty(p,x,{},1,1) == _stock(p,x,{},1,1)
print("5000 generated documents plus boundary and singleton checks passed")

# Exercise sample hits, false positives, narrowed spans and long HTML scans.
for char in ['🐈','a','☀','\ud800','\U0010ffff']:
    data = ['['+'🐈'*127+char+']']*25
    check(data,False)
    check([(0, 'x'*200 + char + '&')],True)
for i in range(250):
    text = ''.join(chr(rng.randint(65536,0x10ffff)) for _ in range(140))
    check(['['+text+']']*17,False)
for i in [0,64,256]:
    for char in ['a','&','<','>',"'",'"']:
        check([(1, 'x'*i+char+'x'*(256-i))],True)
print("fixed-width, fallback and ASCII escape checks passed")
