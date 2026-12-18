"""Emit the fixture digest and exhaustive reference results."""
import hashlib
import json
from pathlib import Path
import workloads as w

source = Path(w.__file__).read_bytes()
print(json.dumps(dict(
    sha256=hashlib.sha256(source).hexdigest(),
    development=[f.__name__ for f in w.DEVELOP],
    held=[f.__name__ for f in w.HELD],
    control=[f.__name__ for f in w.CONTROL],
    results={f.__name__: [str(f(w.matrix(n, seed)))
                          for n in range(3, 8) for seed in range(5)]
             for f in w.DEVELOP + w.HELD + w.CONTROL}), indent=2))
