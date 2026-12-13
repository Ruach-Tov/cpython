import os
import random
import sys
import unittest
from unittest.mock import patch

from adapter import Canvas, Dots, _dots, emit, original, specialize, eligible

direct, runs = specialize(), specialize(True)


class Tests(unittest.TestCase):
    def check(self, c, sep='\n', fast=True):
        expected = original(c, sep)
        for flag, fn in [(False,direct),(True,runs)]:
            self.assertEqual(fn(c, sep), expected)
            if eligible(c):
                result = emit(c._canvas,sep,Dots,flag)
                self.assertEqual(result, expected if fast else None)

    def test_all_patterns(self):
        c = Canvas(16,16)
        for i,row in enumerate(c._canvas):
            for j,dot in enumerate(row):
                dot._dots = 16*i+j
        for sep in ('', '\r\n', '\0', '界', '\ud800'):
            self.check(c,sep)
        self.check(c,'🐈',False)
        self.assertEqual(direct(c,'')[-16:], ''.join(map(chr,range(0x2800,0x2810))))

    def test_random(self):
        rng = random.Random(789)
        for _ in range(150):
            c = Canvas(rng.randint(1,60),rng.randint(1,24))
            for row in c._canvas:
                for d in row:
                    if rng.randrange(4)==0:
                        d._dots=rng.randrange(256)
            self.check(c)

    def test_markers_and_color(self):
        c = Canvas(8,5)
        last=c._canvas[0][-1]
        for marker in ('x','🐈','\0',' '):
            last.marker=marker
            self.check(c,fast=False)
        last.marker=None
        with patch.dict(os.environ,{'FORCE_COLOR':'1','NO_COLOR':''}):
            last.fg='red'
            self.assertIn('\x1b',original(c))
            self.check(c,fast=False)
            last.bg='green'
            self.check(c,fast=False)
        last.fg=last.bg=None
        last.color_kwargs['no_color']=True
        self.check(c,fast=False)
        last.color_kwargs['unexpected']=1
        for fn in (original,direct,runs):
            with self.assertRaisesRegex(TypeError,'unexpected'):
                fn(c)

    def test_custom(self):
        log=[]
        class Custom(Dots):
            def __str__(self):
                log.append(1)
                return 'c'
        c=Canvas(3,3)
        c._canvas[0][-1]=Custom()
        self.assertTrue(direct(c).endswith('c'))
        self.assertEqual(log,[1])
        c._canvas[0][-1]=Dots()
        with patch.object(_dots,'color',lambda v,**kw: 'custom'):
            self.assertEqual(direct(c), 'customcustomcustom\n'*2+'customcustomcustom')
        with patch.object(Dots,'marker',property(lambda self:'!')):
            self.assertEqual(direct(c),'!!!\n!!!\n!!!')
        with patch.object(Dots,'__str__',lambda self:'z'):
            self.assertEqual(direct(c),'zzz\nzzz\nzzz')

    def test_storage(self):
        c=Canvas(4,2)
        d=c._canvas[0][2]
        d._dots=256
        self.check(c,fast=False)
        d._dots=1
        d.__dict__=dict(vars(d))
        self.check(c,fast=False)
        del d._dots
        for fn in (original,direct,runs):
            with self.assertRaises(AttributeError):
                fn(c)
        c._canvas[0].pop(2)
        self.check(c,fast=False)
        c._canvas=[]
        self.check(c,fast=False)

    def test_profile(self):
        c=Canvas(2,2)
        calls=[]
        def observe(frame,event,arg):
            if event=='call' and frame.f_code is Dots.__str__.__code__:
                calls.append(1)
        sys.setprofile(observe)
        try:
            direct(c)
        finally:
            sys.setprofile(None)
        self.assertEqual(len(calls),4)


if __name__=='__main__':
    unittest.main()
