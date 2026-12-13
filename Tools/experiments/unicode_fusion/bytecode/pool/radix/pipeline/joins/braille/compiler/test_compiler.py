import unittest
from unittest.mock import patch
from plotille._canvas import Canvas, Dots
from plotille import _dots
from derive import compile_renderer, emit
import examples
from examples import Board, Tile, Badge


class NotIdentity(Tile):
    def __str__(self):
        return '!' + chr(65+self.rank)


class SideEffect:
    calls = 0
    def __str__(self):
        SideEffect.calls += 1
        return chr(65+self.rank)


class Other:
    def __str__(self):
        return chr(65 + self.value)

    @property
    def value(self):
        return self.rank + 1


class BadBoard:
    def draw(self, sep):
        return sep.join(''.join(map(str, row)) for row in self.rows if row)


class Tests(unittest.TestCase):
    def test_forward(self):
        f = compile_renderer(Board,'display',Tile)
        self.assertEqual(f.__weave_plan__,(Tile,('rank',),65,False,None))
        b = Board([[Tile(0),Tile(1)],[Tile(2),Tile(3)]])
        self.assertEqual(emit(f.__weave_plan__,b.lines,'|'),'AB|CD')
        for sep in ['','\0','☀️','é','🐈']:
            self.assertEqual(f(b,divider=sep),b.display(sep))
        for v in (63,64,-1, 2**20, 0x10ffff-65):
            b.lines[1][1].rank=v
            self.assertEqual(b.display(), f(b))
        for v in (2**80,-66):
            b.lines[1][1].rank=v
            with self.assertRaises((OverflowError,ValueError)):
                f(b)

    def test_second_helper(self):
        f = compile_renderer(Board,'display',Badge)
        self.assertEqual(f.__weave_plan__[2],0x1F600)
        x = Badge(1)
        b = Board([[Badge(0),x]])
        self.assertEqual(emit(f.__weave_plan__,b.lines,''),'😀😁')
        x.right='!'
        self.assertEqual(f(b),'😀😁!')
        x.right=None
        x.settings['frame']='dup'
        with self.assertRaises(TypeError):
            f(b)
        x.settings.clear()
        with patch.object(examples,'surround',lambda *a,**kw:'xx'):
            self.assertEqual(f(b),'xxxx')

    def test_plotille(self):
        f=compile_renderer(Canvas,'plot',Dots)
        c=Canvas(16,16)
        for i,row in enumerate(c._canvas):
            for j,d in enumerate(row):
                d._dots=16*i+j
        for sep in ['','\r\n','🙂','\0']:
            self.assertEqual(emit(f.__weave_plan__,c._canvas,sep),c.plot(sep))
            self.assertEqual(f(c,linesep=sep), c.plot(sep))
        d.marker='🐈'
        self.assertEqual(f(c),c.plot())
        d.marker=None
        with patch.object(_dots,'color',lambda *a,**kw: 'y'):
            self.assertEqual(f(c),c.plot())
        with patch.object(Dots,'marker',property(lambda self:'?')):
            self.assertEqual(f(c),c.plot())
        d.color_kwargs['bad']=1
        with self.assertRaises(TypeError):
            f(c)

    def test_effects_and_fallback(self):
        f=compile_renderer(Board,'display',Tile)
        log=[]
        class Sub(Tile):
            def __str__(self):
                log.append(self.rank)
                return 'x'
        b=Board([[Tile(0),Sub(1)],[Sub(2),Sub(3)]])
        self.assertEqual(f(b),'Ax|xx')
        self.assertEqual(log,[1,2,3])
        b.lines=iter([[Tile(0)],[Tile(2)]])
        self.assertEqual(f(b),'A|C')
        b.lines=[[Tile(1)]]
        with patch.object(Tile,'rank',property(lambda self:3),create=True):
            self.assertEqual(f(b),'D')
        with patch.object(Tile,'__str__',lambda self: 'custom'):
            self.assertEqual(f(b),'custom')
        b.lines[0][0].__dict__={'rank':2}
        self.assertEqual(f(b),'C')

    def test_reject(self):
        for cls in (Other,NotIdentity,SideEffect,int):
            self.assertIs(compile_renderer(Board,'display',cls),Board.display)
        self.assertIs(compile_renderer(BadBoard,'draw',Tile),BadBoard.draw)


if __name__=='__main__':
    unittest.main()
