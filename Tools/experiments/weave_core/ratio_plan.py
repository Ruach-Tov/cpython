"""Experimental compile-time routing. No dispatch in the row loop."""
from importlib.util import module_from_spec, spec_from_file_location
import os
from pathlib import Path
import sys

import numeric_plan as old

folder = Path(os.environ.get('DEST','radix')).resolve()
spec = spec_from_file_location('_ratio_variant', folder/'numeric_plan.py',
                               submodule_search_locations=[str(folder)])
new = module_from_spec(spec)
sys.modules[spec.name] = new
spec.loader.exec_module(new)
assert new._weave_decimal is not old._weave_decimal


def compile_numeric(source, *, policy='exact', destination='str'):
    p = old.compile_numeric(source,policy=policy,destination=destination)
    if policy == 'exact' and p.native_spec and any(op == 'DIV' for op,_ in p.code):
        return new.compile_numeric(source,policy=policy,destination=destination)
    return p
