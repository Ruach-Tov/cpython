"""Exercise the in-tree backend in clean interpreters, without PYTHONPATH."""
import argparse
import os
from pathlib import Path
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent


def check(directory):
    for order in ("none", "json", "xml", "json+xml"):
        for mode in ("off", "on", "explain"):
            flags = [] if mode == "off" else ["-X", "weave=" + mode]
            run = subprocess.run(
                [sys.executable, "-I", "-S", "-B", *flags, HERE / "probe.py",
                 directory, "", order, "unified"], capture_output=True, text=True)
            if run.returncode or run.stdout.strip() != "{}":
                raise RuntimeError((order, mode, run.stdout, run.stderr))
            if mode == "explain":
                for fragment in ("reduced |", "exact integers required",
                                 "Core dict -> sum  accepted",
                                 "Core dict -> sum  declined | replay in Python"):
                    assert fragment in run.stderr, run.stderr
            else:
                assert not run.stderr, run.stderr
            print(order, mode, "16/16", flush=True)


def verify(directory):
    # The historical scripts import helpers by short name. Supply aliases
    # only on the verification subprocess path, never in the installed package.
    with tempfile.TemporaryDirectory() as tmp:
        for name in ("weave", "_unified", "transduce", "unified", "numeric_plan",
                     "field_demand", "prover"):
            Path(tmp, name + ".py").write_text(
                f"import sys\nfrom _weave_core import {name} as impl\n"
                "sys.modules[__name__] = impl\n")
        paths = [tmp, str(ROOT)]
        if directory:
            paths.insert(0, directory)
        env = dict(os.environ, PYTHONPATH=os.pathsep.join(paths), PYTHONSAFEPATH="1")
        for name in ("verify", "verify_progress", "verify_prover",
                     "verify_validation", "verify_decimal", "verify_numeric"):
            subprocess.run([sys.executable, "-B", "-P", "-X", "dev", name + ".py"],
                           env=env, cwd=ROOT, check=True)


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Run without -O")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--directory", type=Path, help="alternate build output")
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    directory = str(args.directory.resolve()) if args.directory else ""
    check(directory)
    if args.verify:
        verify(directory)
