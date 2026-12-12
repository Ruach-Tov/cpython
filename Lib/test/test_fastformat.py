"""Regression coverage for the fastformat-specialize branch."""

import dis
import importlib.machinery
import io
import pathlib
import py_compile
import sys
import tempfile
import unittest


class FormatResults(unittest.TestCase):
    def test_dynamic_precision(self):
        def render(x, p):
            return f"{x:.{p}f}"

        x = 12.3456789
        expected = [format(x, f".{p}f") for p in range(6)]
        for p in [2] * 100 + [3, 1, 5, 0, 4, 2] * 100:
            self.assertEqual(render(x, p), expected[p])

    def test_invalid_presentation(self):
        def render(x, spec):
            return f"{x:{spec}}"

        for x, spec in [(42, "\u0164"), ("abc", "\u0173"),
                        (1.25, "\u0166"), (1.25, "\x1a")]:
            with self.subTest(x=x, spec=spec):
                # Give each case its own adaptive counters.
                render.__code__ = render.__code__.replace()
                with self.assertRaises(ValueError) as expected:
                    format(x, spec)
                for _ in range(100):
                    with self.assertRaises(ValueError) as actual:
                        render(x, spec)
                    self.assertEqual(actual.exception.args, expected.exception.args)

    def test_valid_fill_and_default_type(self):
        for x in (42, "abc", 1.25):
            for spec in ("\u0164>8", "\x1a<8", "10"):
                for _ in range(100):
                    self.assertEqual(f"{x:{spec}}", format(x, spec))

    def test_bytecode_version(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = pathlib.Path(tmp, "sample.py")
            source.write_text('def f(x): return f"{x:.2f}"\n', encoding="utf-8")
            cache = pathlib.Path(py_compile.compile(str(source), doraise=True))
            loader = importlib.machinery.SourcelessFileLoader("sample", str(cache))
            namespace = {}
            exec(loader.get_code("sample"), namespace)
            self.assertEqual(namespace["f"](1.25), "1.25")
            # The parent layout had no FORMAT_WITH_SPEC caches.
            old_magic = (3709).to_bytes(2, "little") + b"\r\n"
            cache.write_bytes(old_magic + cache.read_bytes()[4:])
            with self.assertRaises(ImportError):
                loader.get_code("sample")


if "FORMAT_WITH_SPEC" in dis.opmap:
    from test import support
    import _testinternalcapi

    @support.requires_specialization
    class FormatCache(unittest.TestCase):
        @support.requires_jit_disabled
        def test_dynamic_key_lifetime(self):
            @support.reset_code
            def render(x, spec):
                return f"{x:{spec}}"

            spec = "".join([".", "4", "f"])
            before = sys.getrefcount(spec)
            for _ in range(_testinternalcapi.SPECIALIZATION_THRESHOLD + 10):
                render(1.25, spec)
            self.assertGreater(sys.getrefcount(spec), before)
            support.reset_code(render)
            self.assertEqual(sys.getrefcount(spec), before)

        @support.requires_jit_disabled
        def test_failed_respecialization(self):
            # Run with regrtest -R 3:3 to detect leaked parsed holders.
            class Custom(float):
                def __format__(self, spec):
                    return "custom"

            @support.reset_code
            def render(x):
                return f"{x:.2f}"

            offset = next(i.offset for i in dis.get_instructions(render)
                          if i.opname == "FORMAT_WITH_SPEC")

            def reach(value, expected, opcode):
                for _ in range(4096):
                    self.assertEqual(render(value), expected)
                    code = render.__code__._co_code_adaptive
                    if code[offset] == dis._all_opmap[opcode]:
                        return
                self.fail(f"never reached {opcode}")

            for _ in range(3):
                reach(1.25, "1.25", "FORMAT_WITH_SPEC_FLOAT")
                reach(Custom(1.25), "custom", "FORMAT_WITH_SPEC")
            support.reset_code(render)

        def test_cache_layout(self):
            @support.reset_code
            def render(x):
                return f"{x:.2f}"

            for warm in (False, True):
                if warm:
                    for _ in range(_testinternalcapi.SPECIALIZATION_THRESHOLD + 10):
                        render(1.25)
                for adaptive in (False, True):
                    instructions = list(dis.get_instructions(render, adaptive=adaptive))
                    site, ret = instructions[-2:]
                    self.assertIn(site.opname, ("FORMAT_WITH_SPEC", "FORMAT_WITH_SPEC_FLOAT"))
                    self.assertEqual(ret.opname, "RETURN_VALUE")
                    self.assertTrue(site.cache_info)
                    size = sum(n for _, n, _ in site.cache_info)
                    self.assertEqual(ret.offset, site.offset + 2 * (1 + size))
                    for show in (False, True):
                        out = io.StringIO()
                        dis.dis(render, file=out, adaptive=adaptive, show_caches=show)
                        tail = out.getvalue().split(site.opname, 1)[1]
                        self.assertEqual(tail.count("CACHE"), size if show else 0)

        @support.requires_jit_enabled
        def test_executor_spec_change(self):
            from test.test_capi.test_opt import get_all_executors, get_opnames

            @support.reset_code
            def render(x, spec, count):
                result = ""
                for _ in range(count):
                    result = f"{x:{spec}}"
                return result

            count = 4 * _testinternalcapi.TIER2_THRESHOLD
            try:
                self.assertEqual(render(1.25, ".2f", count), "1.25")
                traces = get_all_executors(render)
                self.assertTrue(any("_FORMAT_FLOAT_SPEC" in get_opnames(ex)
                                    for ex in traces), "format uop was not traced")
                for spec in (".4f", ".2f") * 3:
                    self.assertEqual(render(1.25, spec, count), format(1.25, spec))
            finally:
                support.reset_code(render)


if __name__ == "__main__":
    unittest.main()
