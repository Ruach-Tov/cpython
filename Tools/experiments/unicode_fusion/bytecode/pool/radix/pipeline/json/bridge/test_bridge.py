import json
import random
import sys
import unittest
from unittest.mock import patch

from connect import backend, compile_query
from bench import cases


def query(field, tail=''):
    return compile_query("json.dumps([f'" + field + "' for s in rows]" + tail + ")")


class TestBridge(unittest.TestCase):
    def test_bench(self):
        for name, field, rows in cases():
            f = query(field)
            self.assertEqual(f(rows), f.original(rows), name)
            self.assertEqual(backend.try_weave(rows, f.tape) is None,
                             name in ('wide', 'late_bytes'))

    def test_width_retry(self):
        f = query('{int(s[:8])*2+1:04d}')
        for n in [0, 1, 63, 64, 65, 4096]:
            for rows in (['1']*n, ['1']*n+['5000'], ['-10']*n+['-5000']):
                self.assertEqual(backend.try_weave(rows, f.tape), f.original(rows))
                self.assertEqual(f(tuple(rows)), f.original(rows))

    def test_formats(self):
        rng = random.Random(524)
        for spec in ['02d','08X','010x','04b','06o','064b','d']:
            f = query('🐈\\t"{int(s[:8],16)*3+2:'+spec+'}\\\\')
            rows = ['%x' % rng.randrange(-2**25, 2**25) for _ in range(1000)]
            self.assertEqual(backend.try_weave(rows, f.tape), f.original(rows))

    def test_direct_and_mixed(self):
        f = query('{int(s[:2],16):03d}:{int(s[2:])+3:04d}')
        negative = query('{int(s[:2],16):03d}:{int(s[-2:])+3:04d}')
        self.assertFalse(hasattr(negative, "tape"))
        self.assertEqual(negative(["ab12"]), f(["ab12"]))
        rows = ['ab12','CD04','FF22']*100
        self.assertEqual(backend.try_weave(rows, f.tape), f.original(rows))

    def test_callbacks_once(self):
        events = []

        class Item(str):
            def __getitem__(self, key):
                events.append(('get', key))
                return '99'

        class Items(list):
            def __iter__(self):
                events.append('iter')
                return super().__iter__()

        f = query('{int(s[:2])*2:04d}')
        for rows in (['12', Item('00')], Items(['12', Item('00')])):
            events.clear()
            self.assertEqual(f(rows), '["0024", "0198"]')
            self.assertEqual(events, (['iter'] if type(rows) is Items else []) +
                             [('get', slice(None, 2))])

    def test_local_parse(self):
        f = query('{int(s[:8],16)*2+1:08d}')
        for x in (' -3', '0x42', '1_2', '  +2 ', '+0X_FF', '00AB ', '１２３', '٣٣'):
            self.assertEqual(backend.try_weave([x], f.tape), f.original([x]))
        for x in ('12\0', '0x', '0__0', '23z', '-', '1_'):
            self.assertIsNone(backend.try_weave([x], f.tape))
            with self.assertRaises(ValueError):
                f([x])

    def test_first_error(self):
        f = query('{int(s[:2])*2:04d}')
        for bad in ('1Z', '', '+', '--', None, b'x'):
            with self.assertRaises((TypeError, ValueError)) as a:
                f.original(['11', bad, 'ab'])
            with self.assertRaises(type(a.exception)) as b:
                f(['11', bad, 'ab'])
            self.assertEqual(a.exception.args, b.exception.args)

    def test_fallback(self):
        for field in ('{int(s[:4])+1:,d}', '{int(s[:4])+1!r}', '{s.upper()}'):
            f = query(field)
            self.assertFalse(hasattr(f, 'tape'))
        f = query('{int(s[:4])+1:05d}', ', indent=2')
        self.assertFalse(hasattr(f, 'tape'))
        f = query('{int(s[:4])+1:05d}')
        for rows in [['１２'],['1_0'],[' 10'],[b'42']]:
            self.assertEqual(f(rows), f.original(rows))
        self.assertEqual(f(iter(['123'])), '["00124"]')

    def test_callable(self):
        f = query('{int(s[:4])+1:05d}')
        with patch.object(json, 'dumps', lambda data: data):
            self.assertEqual(f(['2']), ['00003'])
        with patch.object(json.JSONEncoder, 'encode', lambda self, data: data):
            self.assertEqual(f(['2']), ['00003'])
        old = sys.getprofile()
        calls = []
        def hook(frame, event, arg):
            if event == 'call' and frame.f_code is json.dumps.__code__:
                calls.append(True)
        try:
            sys.setprofile(hook)
            self.assertEqual(f(['2']), '["00003"]')
        finally:
            sys.setprofile(old)
        self.assertEqual(calls, [True])

    def test_invalid_plan(self):
        for tape in [(), (None,), ((2, 0, None, None),), ((4, 8, None, None),),
                     ((1,1,None,None),)*129, ((5,0,'🐈',None),)]:
            self.assertIsNone(backend.try_weave(['42'], tape))


if __name__ == '__main__':
    unittest.main()
