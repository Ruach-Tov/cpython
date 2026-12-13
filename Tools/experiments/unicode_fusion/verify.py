from adaptive import pretty
import pprint, random, sys, unittest
from pathlib import Path
import direct, stable
from fusion import variant, guarded

P = pprint.PrettyPrinter
class Text(str):
    def __str__(self):
        return 'converted'
class Custom:
    def __repr__(self):
        return Text('custom')
class Child(P):
    def format(self, obj, *args):
        if type(obj) is int:
            return 'number', True, False
        return super().format(obj, *args)
class L(list):
    pass
class D(dict):
    pass

cycle = []
cycle.append(cycle)
rng = random.Random(218)
def tree(n):
    if not n or rng.randrange(4) == 0:
        return rng.choice([True, None, 10**30, '🐈', '中', 'é', 'a\0b', b'ab', 0.125, 'x'])
    children = [tree(n-1) for _ in range(rng.randrange(5))]
    return rng.choice([children, tuple(children), dict(enumerate(children))])

cases = [cycle, [cycle], {Custom():Custom()}, [Custom()], L([1, 2]), D(a=[3]),
         {'x':(1,)}, [1, 2], 'é', '中', '🐈', 'a\0b', [], {}, ()]
cases.extend(tree(4) for _ in range(500))
def run(p, x):
    return p._safe_repr(x, {}, p._depth, 0), p.pformat(x)
for mode in ['stock','writer','join','guarded','native']:
    for i, x in enumerate(cases):
        p = (Child if i % 9 == 7 else P)(width=15+i%60, depth=2 if i%4 else None,
                sort_dicts=bool(i%2), compact=bool(i%3), underscore_numbers=bool(i%5))
        P._safe_repr = variant('stock')
        expected = run(p,x)
        P._safe_repr = pretty if mode == 'native' else guarded if mode == 'guarded' else variant(mode)
        actual = run(p,x)
        assert actual == expected, (mode,i,actual,expected)
        for text in [actual[0][0], actual[1]]:
            assert direct.read(text) == stable.read(text) == text
    print(mode, len(cases), 'passed')
    if len(sys.argv)>1:
        from importlib.util import spec_from_file_location, module_from_spec
        if 'test' not in sys.modules:
            spec = spec_from_file_location("test", Path(sys.argv[1]) / "test/__init__.py")
            sys.modules["test"] = module_from_spec(spec)
            spec.loader.exec_module(sys.modules["test"])
        suite = unittest.defaultTestLoader.loadTestsFromName('test.test_pprint')
        assert unittest.TextTestRunner().run(suite).wasSuccessful()
