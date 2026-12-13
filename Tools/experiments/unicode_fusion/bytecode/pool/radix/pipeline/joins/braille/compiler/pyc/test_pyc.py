from pathlib import Path
import os
import subprocess
import sys
import tempfile
import unittest

EXAMPLE = (Path(__file__).resolve().parents[1]/'examples.py').read_text()
PRELUDE = """
import sys, os
from pathlib import Path
from link import Site
from weave_cache import enable,stats
root = Path(sys.argv[1])
sys.path.insert(0,str(root))
enable(root)
import shapes as m
site, = [s for s in vars(m).values() if type(s) is Site]
b = m.Board([[m.Tile(0), m.Tile(1)]])
"""


class Checks(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.src = self.root/'shapes.py'
        self.src.write_text(EXAMPLE)

    def child(self,body,pre=PRELUDE):
        subprocess.run([sys.executable,'-X',f'pycache_prefix={self.root}/cache',
                        '-c',pre+body,str(self.root)],check=True)

    def test_restart(self):
        self.child("""
assert stats==dict(compiled=1,cached=0)
assert 'weave1co' in m.__spec__.cached and Path(m.__spec__.cached).exists()
assert not site.bound
assert b.display()=='AB' and not site.bound
assert b.display()=='AB' and site.hits==1
""")
        self.child("""
assert stats==dict(compiled=0,cached=1)
assert 'analyze' not in sys.modules and 'derive' not in sys.modules
for i in range(20): assert b.display()=='AB'
assert site.links==1 and site.hits==19
assert 'analyze' not in sys.modules
""")
        self.child("""
import sys
sys.path.insert(0,sys.argv[1])
import shapes as m
assert m.Board([[m.Tile(0)]]).display()=='A'
assert not any(k.startswith('_weave_site_') for k in vars(m))
""",'')

    def test_same_timestamp(self):
        self.child("assert b.display()==b.display()=='AB'")
        st=self.src.stat()
        self.src.write_text(EXAMPLE.replace('+ 65','+ 66'))
        os.utime(self.src,ns=(st.st_atime_ns,st.st_mtime_ns))
        self.assertEqual(st.st_size,self.src.stat().st_size)
        self.child("assert stats['compiled']==1 and b.display()==b.display()=='BC' and site.hits==1")

    def test_guards(self):
        self.child("""
assert b.display()==b.display()=='AB'
b.lines = [[m.Badge(0)]]
assert b.display()=='😀' and not site.bound
assert b.display()=='😀' and site.links==2
m.surround = lambda *a,**kw: 'x'
assert b.display()=='x' and not site.bound
m.Badge.__str__ = lambda self:'new'
assert b.display()=='new'
""")

    def test_failure_order(self):
        self.child("""
assert b.display()==b.display()=='AB'
log=[]
class Special(m.Tile):
    def __str__(self):
        log.append(self.rank)
        if self.rank==2: raise ValueError('stop')
        return 'z'
b.lines=[[Special(1),Special(2),Special(3)]]
try: b.display()
except ValueError as err: assert str(err)=='stop'
else: raise AssertionError
assert log==[1,2]
""")

    def test_persisted_side_effects(self):
        self.src.write_text(EXAMPLE.replace("return chr(self.rank + 65)",
                                            "self.rank += 1\n        return chr(self.rank + 65)"))
        self.child("""
assert b.display()=='BC' and b.display()=='CD'
assert not site.links and not site.hits
""")

    def test_kw_and_fallback(self):
        self.child("""
b.lines = [[m.Badge(0)]]
assert b.display()==b.display()=='😀'
b.lines[0][0].settings['frame']='duplicate'
try: b.display()
except TypeError: pass
else: raise AssertionError
assert not site.bound
""")

    def test_mutation(self):
        self.child("""
assert b.display()==b.display()=='AB'
b.lines[0][0].rank=25
assert b.display()=='ZB' and site.hits==2
m.Tile.rank=property(lambda self:3)
assert b.display()=='DD' and not site.bound
""")

    def test_no_write(self):
        self.child("""
assert not Path(m.__spec__.cached).exists()
assert b.display()==b.display()=='AB' and site.hits==1
""", 'import sys; sys.dont_write_bytecode=True\n'+PRELUDE)

    def test_truncated(self):
        self.child("Path(m.__spec__.cached).write_bytes(b'bad')")
        self.child("assert stats['compiled']==1 and b.display()==b.display()=='AB'")


if __name__=='__main__':
    unittest.main()
