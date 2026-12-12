import sys
from test.test_json import CTest, pyjson


class TestSegmentedEncoding(CTest):
    def test_fragments(self):
        for size in (4095, 4096, 4097, 65536):
            text = 'a' * size
            obj = [text, text, {text: [text, 'é' * size, '🐈']},
                   text + '"', text + '\n', text + '\\', '\ud800', text]
            for ascii_only in (True, False):
                for indent in (None, 2):
                    with self.subTest(size=size, ascii_only=ascii_only,
                                      indent=indent):
                        kw = dict(ensure_ascii=ascii_only, indent=indent)
                        self.assertEqual(self.dumps(obj, **kw),
                                         pyjson.dumps(obj, **kw))

    def test_subclass_and_separators(self):
        class Text(str):
            def __str__(self):
                raise AssertionError('unexpected str()')

        s = 'x' * 8192
        obj = [s, s, Text(s), {Text(s): s}, '🐈']
        kw = dict(ensure_ascii=False, separators=(' | ', ' -> '))
        self.assertEqual(self.dumps(obj, **kw), pyjson.dumps(obj, **kw))

    def test_cleanup(self):
        s = 'q' * 8192
        cycle = []
        cycle.append(cycle)
        for suffix, error in [(cycle, ValueError), (object(), TypeError),
                              (float('nan'), ValueError)]:
            obj = [s, s, suffix]
            count = sys.getrefcount(s)
            with self.assertRaises(error):
                self.dumps(obj, allow_nan=False)
            self.assertEqual(sys.getrefcount(s), count)
        count = sys.getrefcount(s)
        self.dumps([s, s, s])
        self.assertEqual(sys.getrefcount(s), count)

    def test_reentrant_default(self):
        s = 'a' * 4096
        obj = [s, s, object(), s]

        def default(value):
            return self.dumps([s, s, '🐈'], ensure_ascii=False)

        self.assertEqual(self.dumps(obj, default=default),
                         pyjson.dumps(obj, default=default))

    def test_flat_arrays(self):
        for n in (15, 16, 17, 256):
            for tail in ('🐈', 'é', '\ud800', '"', '\x7f', '\x00'):
                items = ['x' * 4096] + [str(i).zfill(256) for i in range(n)]
                items[-1] += tail
                for ascii_only in (True, False):
                    kw = dict(ensure_ascii=ascii_only, separators=('💡', ':'))
                    self.assertEqual(self.dumps(items, **kw),
                                     pyjson.dumps(items, **kw))

    def test_ascii_boundaries(self):
        for length in (127, 128, 129, 4095, 4096, 4097):
            for code in range(128):
                text = 'a' * (length - 1) + chr(code)
                for ascii_only in (False, True):
                    obj = [text, text]
                    self.assertEqual(self.dumps(obj, ensure_ascii=ascii_only),
                                     pyjson.dumps(obj, ensure_ascii=ascii_only))

    def test_prefix_reuse(self):
        for char in ('x', 'é', '猫', '🐈'):
            prefix = char * 65536
            for suffix in ('y' * 4096, 'z' * 65536, '🐈' * 4096, 'w' * 131072):
                data = [prefix, suffix, 'end']
                expected = pyjson.dumps(data, ensure_ascii=False)
                self.assertEqual(self.dumps(data, ensure_ascii=False), expected)
                self.assertEqual(prefix, char * 65536)
