"""Report compiled entries with independently derived shortest ASCII witnesses."""
import csv
import sys

import _properties as p
from pack_cases import rules
from test_states import witnesses

out = csv.writer(sys.stdout,lineterminator='\n').writerow
out(['rules','remaining_hex','action','first','last','witness_repr'])
for n in (4,8):
    current = rules[:n]
    classifier = p.pack(tuple(map(p.policy,current)),'dispatch')
    paths = witnesses(current)
    for mask,(op,a,b) in enumerate(p.states(classifier)):
        assert (mask in paths)==(op!='unreachable')
        if mask in paths:
            assert classifier('',(paths[mask],))[0]==(1<<n)-1-mask
        out([n,f'{mask:02x}',op,a,b,repr(paths[mask]) if mask in paths else ''])
