"""Load this checkout's private package without importing its entire stdlib."""
import importlib.util
from pathlib import Path
import sys

if '_weave' not in sys.modules:
    init = Path(__file__).resolve().parents[4] / 'Lib' / '_weave' / '__init__.py'
    spec = importlib.util.spec_from_file_location('_weave', init)
    package = importlib.util.module_from_spec(spec)
    sys.modules['_weave'] = package
    spec.loader.exec_module(package)

from _weave.compiler import compile_source
