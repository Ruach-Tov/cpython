from pathlib import Path
import random
import subprocess
import sys
import tempfile
import unittest

from analyze import lower
from link import install, TAG


def module(source):
    code = lower(source.encode(), 'case.py', TAG)
    ns = {}
    install(code, ns)
    exec(code, ns)
    return ns


class BoundaryTests(unittest.TestCase):
    def test_unicode(self):
        rng = random.Random(8)
        pool = ['a',' ', '\x00','\t','\n','é','界','🐈','\ud800','\u3000','\x1c']
        strings = ['',' '*500,'a '*300,'a\u0301','🐈'*500]
        strings += [chr(i)+'x'+chr(i) for i in range(sys.maxunicode+1) if chr(i).isspace()]
        strings += [''.join(rng.choices(pool,k=rng.randrange(50))) for _ in range(500)]
        for mode in ('strip','lstrip','rstrip'):
            for arg in ['', 'None', *map(repr,pool)]:
                expr = f'len(s.{mode}({arg}))'
                src = f'def f(s): return {expr}'
                ns = module(src)
                self.assertIn('_weave_length_'+mode,ns)
                base = {}
                exec(src,base)
                for text in strings:
                    self.assertEqual(ns['f'](text),base['f'](text))

    def test_fallback(self):
        log = []
        class S(str):
            def rstrip(self,*args):
                log.append(args)
                return 'x'
        ns = module("def f(get): return len(get().rstrip(' '))")
        def get():
            log.append('get')
            ns['len'] = lambda x: 99
            return S('y')
        self.assertEqual(ns['f'](get),1)
        self.assertEqual(log,['get',(' ',)])
        self.assertEqual(ns['f'](get),99)
        ns['len'] = lambda x: x
        self.assertEqual(ns['f'](lambda:'clean  '),'clean')
        with self.assertRaises(AttributeError):
            ns['f'](lambda:42)
        class Bad:
            def strip(self):
                raise ValueError('stop')
        with self.assertRaisesRegex(ValueError,'stop'):
            module('def f(x): return len(x.strip())')['f'](Bad())

    def test_form(self):
        class Arg:
            def lstrip(self,*args):
                return args
        for text,n in [('',0),('None',1)]:
            self.assertEqual(module(f'def f(x): return len(x.lstrip({text}))')['f'](Arg()),n)
        for arg in ["'xy'", "''", "v", "v()", "chars='x'"]:
            self.assertNotIn('_weave_length_strip',module(f'def f(x): return len(x.strip({arg}))'))
        ns=module('from __future__ import annotations\ndef f(s: len(t.strip())): return len(s.strip())')
        self.assertEqual(ns['f'].__annotations__['s'],'len(t.strip())')

    def test_cold_bootstrap_and_cache(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)
            (p/'target.py').write_text('def go(s): return len(s.rstrip(" "))')
            code = """
from pathlib import Path
import sys
import weave_cache as w
root=Path(sys.argv[1])
sys.path.insert(0,str(root))
runtime=Path(w.__file__).parent
w.enable(runtime.parent,root)
import target
assert target.go('abc   ')==3
assert '_weave_length_rstrip' in vars(target)
assert w.stats[sys.argv[2]]==1, w.stats
if sys.argv[2]=='compiled':
    import analyze,derive
    assert type(analyze.__loader__) is not w.Loader
    assert type(derive.__loader__) is not w.Loader
else:
    assert 'analyze' not in sys.modules
"""
            for mode in ('compiled','cached'):
                subprocess.run([sys.executable,'-X',f'pycache_prefix={p}/cache','-c',
                                code,tmp,mode],check=True)


if __name__=='__main__':
    unittest.main()
