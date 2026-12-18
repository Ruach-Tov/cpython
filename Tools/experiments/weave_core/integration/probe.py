"""Child process for audit.py. Run once per import order and switch."""
import sys


def distance(xs):
    return sum((x - y)**2 for x in xs for y in xs)


def check(directory, core, order, variant):
    if "json" in order:
        import json
    if "xml" in order:
        from xml.etree import ElementTree
    before = {key: sys.modules.get(key) for key in ("_json", "_elementtree")}
    if variant == "unified":
        from _weave import core as weave
        assert "_weave_core" not in sys.modules
        if directory:
            sys.path.insert(0, directory)
        if order == "none":
            # Numeric-only callers should not have to load an XML parser.
            p = weave.compile_numeric("float(x)", policy="preserve")
            assert p({"x": "1.2300"}) == "1.2300"
            assert weave.explain(p) == p.explain()
            assert "_weave_core.weave" not in sys.modules
            assert "_weave_core._xml" not in sys.modules
        plan = weave.compile("q*p")
        from _weave_core import _xml
    else:
        sys.path[:0] = [directory, core]
        import weave
    import json
    import _json
    import _elementtree
    from xml.etree import ElementTree as ET

    for key, module in before.items():
        if module is not None:
            assert sys.modules[key] is module
    if variant in ("private", "unified"):
        assert not hasattr(_json, "_csv_matrix")
        if variant == "private":
            for name in ("_json", "_elementtree"):
                assert sys.modules[name] is not sys.modules["_weave_trial." + name]
        else:
            assert _xml.ParseError is ET.ParseError
            assert _xml.XMLParser is not ET.XMLParser
            assert "LOAD q" in weave.explain(plan)
            total = plan.bind("dict", "sum")
            assert total([{"q": 2, "p": 3}]) == 6
            assert total([{"q": 2**70, "p": 3}]) == 3 * 2**70
        assert not hasattr(_elementtree.XMLParser, "_select_events")
    assert json.loads(json.dumps({"x": 17})) == {"x": 17}
    assert ET.fromstring("<r>17</r>").text == "17"
    plan = weave.compile("q*p")
    cases = {
        "dict": [{"q": 2, "p": 3}, {"p": 4, "q": 5}],
        "json": '[{"q":2,"p":3},{"p":4,"q":5}]',
        "csv": "q,p\n2,3\n5,4\n",
        "xml": "<r><row><q>2</q><p>3</p></row><row><p>4</p><q>5</q></row></r>",
    }
    expected = {"sum": 26, "json": '[{"total": 6}, {"total": 20}]',
                "csv": "total\r\n6\r\n20\r\n", "array": [6., 20.]}
    failures = {}
    for source, data in cases.items():
        for dest, answer in expected.items():
            try:
                bound = plan.bind(source, dest)
                assert bound.program is plan.program
                actual = bound.native(data)
            except (AttributeError, TypeError, NotImplementedError) as exc:
                failures[source + "/" + dest] = type(exc).__name__ + ": " + str(exc)
                continue
            assert actual is not NotImplemented
            if dest == "array":
                assert actual.format == "d" and actual.c_contiguous
                actual = actual.tolist()
            assert actual == answer, (source, dest, actual)
    if variant in ("private", "unified"):
        # A valid row followed by a broken document must not publish output.
        malformed = "<r><row><p>7</p><q>4</q></row>"
        try:
            ET.fromstring(malformed)
        except ET.ParseError as exc:
            expected_error = (exc.args, exc.code, exc.position)
        else:
            raise AssertionError("invalid XML accepted by reference")
        try:
            plan.bind("xml", "json")(malformed)
        except ET.ParseError as exc:
            assert type(exc) is ET.ParseError
            assert (exc.args, exc.code, exc.position) == expected_error
        else:
            raise AssertionError("invalid XML accepted by binding")
    from fractions import Fraction
    exact = weave.compile_numeric("float(x)/float(y)", policy="exact",
                                  destination="rational")
    assert exact({"x": "1", "y": "3"}) == Fraction(1, 3)
    assert distance(list(range(256))) == 715816960
    assert distance([1.0] * 256) == 0.0
    if sys._xoptions.get("weave") == "on":
        assert "_weave.explain" in sys.modules
    if variant == "unified":
        assert not failures, failures
        for name in ("weave", "unified", "prover", "numeric_plan", "transduce",
                     "_unified", "arrays", "field_demand", "_weave_decimal"):
            assert name not in sys.modules, name
    print(json.dumps(failures, sort_keys=True))


if __name__ == "__main__":
    check(*sys.argv[1:])
