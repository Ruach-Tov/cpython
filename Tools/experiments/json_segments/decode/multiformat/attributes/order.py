"""Matched, separate workers differing only in the stopping condition."""
import sys
from pathlib import Path
here = Path(__file__).resolve().parent
sys.path.insert(1, str(here.parent))
if sys.argv[-1] in ('full', 'opt'):
    sys.path.insert(0, str(here/sys.argv[-1]))

import _elementtree
import measure as m
import weave


def cases():
    for n in (2, 8, 40, 80):
        extra = [f'k{i}="{i+300}"' for i in range(n-2)]
        for label, start in [('first',0), ('last',len(extra))]:
            if n == 2 and label == 'last':
                continue
            attrs = ' '.join(extra[:start]+['price="300"', 'quantity="7"']+extra[start:])
            text = '<root>'+f'<row {attrs}/>'*512+'</root>'
            run = weave.bind(weave.compile_sum(), 'xml_attributes', 'price', 'quantity')
            yield f'{label}_{n}', lambda text=text: run(text)


if __name__ == '__main__':
    m.__file__ = __file__
    m.paths = {key: m.root/'shared' for key in ('full', 'opt')}
    m.cases = cases
    if len(sys.argv) == 1:
        m.report()
    elif sys.argv[1] == 'worker':
        assert Path(_elementtree.__file__).resolve().parent == here/sys.argv[2]
        m.bench.cases = cases
        m.bench.root = m.root
        m.bench.worker('shared')
    else:
        m.run(int(sys.argv[1]))
