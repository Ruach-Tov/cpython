"""Launch a trusted script with Weave enabled for imports under one root."""
from pathlib import Path
import runpy
import sys
from weave_cache import enable

if __name__ == '__main__':
    if len(sys.argv) < 3:
        raise SystemExit('usage: run_weave.py IMPORT_ROOT SCRIPT [ARG ...]')
    enable(sys.argv[1])
    sys.argv = sys.argv[2:]
    sys.path.insert(0, str(Path(sys.argv[0]).resolve().parent))
    runpy.run_path(sys.argv[0], run_name='__main__')
