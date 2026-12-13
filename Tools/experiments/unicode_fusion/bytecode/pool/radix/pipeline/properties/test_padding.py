import random
import unittest
from adapter import variant
from padding import compile_pad, install


class PaddingTests(unittest.TestCase):
    def test_fixed_dynamic(self):
        for align in '<>^':
            for fill in ' .0🙂\x1b\n\0界':
                dynamic = compile_pad(fill + align + '{}s')
                render = dynamic.renderer()
                for width in range(1, 16):
                    spec = fill + align + str(width) + 's'
                    fixed = compile_pad(spec)
                    self.assertEqual(dynamic.bind(width), fixed)
                    for v in ('', 'ab', '界', '🙂x', 'longer string', '\n'):
                        expected = format(v, spec)
                        self.assertEqual(render(width, v), expected)
                        self.assertEqual(fixed.renderer()(None, v), expected)
                        for query in ('\n\x1b', ' ', '0', '\0', '.'):
                            answer = not any(c in expected for c in query)
                            self.assertEqual(fixed.excludes(query, [v]), answer)
                            self.assertEqual(dynamic.excludes(query, [v], width=width), answer)

    def test_composition(self):
        p = compile_pad('\x1b>3s')
        self.assertTrue(p.excludes('\x1b', ['abc', 'more']))
        self.assertFalse(p.excludes('\x1b', ['abc', 'x']))
        self.assertFalse(p.excludes('\n', ['abc', 'xyz'], '\n'))
        self.assertTrue(p.excludes('\n', ['abc'], '\n'))
        self.assertTrue(p.excludes('\x1b', []))
        self.assertFalse(p.excludes('x', [1]))
        self.assertTrue(p.excludes_after_str('x', [1, None, False, -1.2]))
        self.assertFalse(p.excludes_after_str('\x1b', [1234]))
        self.assertFalse(p.excludes('x', ['x']))
        self.assertTrue(compile_pad('>{}s').excludes_after_str('\r\n', [1.5], width=0))

    def test_guards(self):
        class S(str):
            def __format__(self, spec):
                return 'custom ' + spec
        p = compile_pad('>{}s')
        self.assertFalse(p.excludes('z', [S('s')], width=1))
        m = variant()
        install(m)
        self.assertEqual(m._padleft(5, S('x')), 'custom >5s')
        for bad in ('>01s', '2d', '<-1s', '>{x}s', '>4.1s'):
            with self.assertRaises(ValueError):
                compile_pad(bad)
        with self.assertRaises(ValueError):
            p.bind(-1)

    def test_printer(self):
        base, trial = variant(), variant()
        install(trial)
        rng = random.Random(102)
        for _ in range(150):
            rows = [rng.choices(['abc', '🙂界', 'a\nb', '\x1b[31mred\x1b[0m',
                                 1.2, None, -234], k=4) for _ in range(5)]
            kw = dict(stralign=rng.choice(['left', 'center', 'right']),
                      numalign=rng.choice(['decimal', 'right', 'center']),
                      tablefmt=rng.choice(['grid', 'plain', 'simple']))
            self.assertEqual(base.tabulate(rows, **kw), trial.tabulate(rows, **kw))


if __name__ == '__main__':
    unittest.main()
