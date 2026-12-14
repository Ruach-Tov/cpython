"""Use parent workload and harness with distinct stock and selective parsers."""
from pathlib import Path
import sys

here = Path(__file__).resolve().parent
sys.path.insert(1, str(here.parent))
if sys.argv[-1] == 'shared':
    sys.path.insert(0, str(here/'opt'))

import _elementtree
import programs
import measure as m
import weave


def cases():
    for name, fn in programs.cases():
        if name.startswith('xml_'):
            yield name, fn


if __name__ == '__main__':
    m.__file__ = __file__
    m.cases = cases
    if len(sys.argv) == 1:
        m.report()
    elif sys.argv[1] == 'worker':
        optimized = sys.argv[2] == 'shared'
        assert (Path(_elementtree.__file__).resolve().parent == here/'opt') == optimized
        assert hasattr(_elementtree.XMLParser, '_select_start_names') == optimized
        assert (Path(weave.native.__file__).resolve().parent == here/'opt') == optimized
        m.bench.cases = cases
        path = m.paths[sys.argv[2]]
        m.bench.root = path.parent
        m.bench.worker(path.name)
    else:
        m.run(int(sys.argv[1]))
