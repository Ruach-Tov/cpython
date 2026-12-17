"""Assert structural work avoided on a settled SQL hit."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from persistent_plan import Session, sqlite3, tier
from tier_holdouts import held

_, src, fields, rows, _ = list(held())[3]
with TemporaryDirectory() as tmp:
    module = Path(tmp) / 'example.py'
    module.touch()
    with Session(module, src, fields) as s:
        expected = s.batch(rows)
        assert s.searches == 1
    statements = []
    connect = sqlite3.connect

    def traced(*args, **kwargs):
        db = connect(*args, **kwargs)
        db.set_trace_callback(statements.append)
        return db

    with patch.object(sqlite3, 'connect', traced), patch.object(
            tier.graph, 'compile_numeric', wraps=tier.graph.compile_numeric) as compile_plan:
        with Session(module, src, fields) as s:
            assert s.batch(rows) == expected
            assert s.batch(rows) == expected
            assert (s.searches, s.hits) == (0, 2)
        assert [c.args[0] for c in compile_plan.call_args_list] == [src, s.candidate]
    assert [q.split()[0].upper() for q in statements] == ['PRAGMA', 'SELECT']
print('Two compiles, one lookup, no schema changes or writes')
