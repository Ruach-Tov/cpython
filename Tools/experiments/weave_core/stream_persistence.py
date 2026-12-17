"""Accumulate cubic evidence across 178 independent interpreter invocations."""
from pathlib import Path
import subprocess
import sys
import tempfile


def once(module):
    from egraph_cases import fixtures
    from persistent_plan import Session
    _, source, fields, rows, oracle = next(fixtures(False))
    with Session(module, source, fields) as s:
        data = rows * 2
        result = s.batch(data)
        assert result == [str(oracle(**{k: int(v) for k, v in r.items()})) + '.0'
                          for r in data]
        print(s.credit, s.searches, s.hits)


if __name__ == '__main__':
    if len(sys.argv) > 1:
        once(sys.argv[1])
    else:
        with tempfile.TemporaryDirectory() as tmp:
            module = Path(tmp) / 'stream.py'
            module.touch()
            for i in range(178):
                values = subprocess.check_output(
                    [sys.executable, __file__, str(module)], text=True)
                credit, searches, hits = map(int, values.split())
                assert credit == min(i, 177) * 30720
                assert searches == (i == 176) and hits == (i == 177)
                if i in (0, 175, 176, 177):
                    print(i + 1, credit, searches, hits)
