"""Reproduce Core import collisions and test a disposable private layout."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
CORE = HERE.parent


def stage(build, private):
    """Move only the two shadowing names under a package in scratch."""
    package = private / "_weave_trial"
    package.mkdir(parents=True)
    (package / "__init__.py").touch()
    (package / "xml_bridge.py").write_bytes((HERE / "xml_bridge.py").read_bytes())
    for name in ("_json", "_elementtree", "_unified", "_weave_decimal"):
        source = build / (name + ".so")
        if source.exists():
            target = package if name in ("_json", "_elementtree") else private
            (target / source.name).symlink_to(source)
    for name in ("arrays.py", "transduce.py", "unified.py", "weave.py"):
        source = (CORE if name == "weave.py" else build) / name
        text = source.read_text()
        if name != "weave.py":
            assert text.count("partial(decoder.scan_once,") == 1
            text = text.replace("import _json\n", "")
            text = text.replace("partial(decoder.scan_once,",
                                "partial(_json.make_scanner(decoder),")
            text = "from _weave_trial import _json\n" + text
        if name in ("unified.py", "weave.py"):
            assert text.count("ET.XMLParser(target=target)") == 1
            text = text.replace("ET.XMLParser(target=target)",
                                "_elementtree.XMLParser(target=target)")
            assert text.count("ET.fromstring(doc, parser=parser)") == 1
            text = text.replace("ET.fromstring(doc, parser=parser)",
                                "xml_bridge.parse(doc, parser)")
            text = "from _weave_trial import _elementtree, xml_bridge\n" + text
        (private / name).write_text(text)


def main(build, private):
    stage(build, private)
    for layout, directory in (("original", build), ("private", private)):
        for order in ("none", "json", "xml", "json+xml"):
            for mode in ("off", "on", "explain"):
                flags = [] if mode == "off" else ["-X", "weave=" + mode]
                run = subprocess.run(
                    [sys.executable, "-I", "-S", "-B", *flags, HERE / "probe.py",
                     directory, CORE, order, layout], capture_output=True, text=True)
                if run.returncode:
                    raise RuntimeError((layout, order, mode, run.stderr))
                if mode == "explain":
                    assert "reduced |" in run.stderr, run.stderr
                    assert "exact integers required" in run.stderr, run.stderr
                else:
                    assert not run.stderr, run.stderr
                failures = json.loads(run.stdout)
                print(layout, order, mode, 16 - len(failures),
                      *sorted(failures), flush=True)
                if layout == "private" or order == "none":
                    assert not failures


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Run without -O")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("build", type=Path, help="output directory of build.sh")
    parser.add_argument("--verify", action="store_true", help="run Core checks")
    parser.add_argument("--extended", action="store_true", help="build optional tiers")
    args = parser.parse_args()
    with TemporaryDirectory() as scratch:
        main(args.build.resolve(), Path(scratch))
        if args.verify:
            env = dict(os.environ, PYTHONPATH=os.pathsep.join((scratch, str(CORE))))
            for test in ("verify", "verify_progress", "verify_prover",
                         "verify_validation", "verify_decimal", "verify_numeric"):
                subprocess.run([sys.executable, "-B", "-P", "-X", "dev", test + ".py"],
                               env=env, cwd=CORE, check=True)
        if args.extended:
            subprocess.run(["bash", HERE / "extended.sh", scratch], cwd=CORE,
                           env=dict(os.environ, W=sys.executable), check=True)
