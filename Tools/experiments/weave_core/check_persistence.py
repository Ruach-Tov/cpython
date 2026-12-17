"""Run with the Weave operand build. Uses disposable modules and caches."""
from pathlib import Path
import os
import sqlite3
import subprocess
import sys
import tempfile

from persistent_plan import Session, location
from tier_holdouts import held
from egraph_cases import fixtures
from verify_decimal import outcome
from verify_numeric_prover import E, F
from tier_plan import Domain, graph

_, source, domains, rows, oracle = list(held())[3]
expected = [str(oracle(**{k: int(v) for k, v in r.items()})) + '.0' for r in rows]


def worker(module):
    with Session(module, source, domains) as session:
        assert session.batch(rows) == expected
        return session.searches, session.hits


def test(module):
    def child(*flags, **env):
        return subprocess.check_output(
            [sys.executable, *flags, __file__, str(module)],
            env=dict(os.environ, **env), text=True).strip()

    path = location(module)
    assert child('-B') == '(1, 0)'
    assert child(PYTHONDONTWRITEBYTECODE='1') == '(1, 0)'
    assert not path.parent.exists()
    prefix = module.parent / 'redirect'
    assert child('-X', 'pycache_prefix=' + str(prefix)) == '(1, 0)'
    assert list(prefix.rglob('plans.sqlite3')) and not path.exists()
    assert child() == '(1, 0)'
    snapshot = path.read_bytes(), path.stat().st_mtime_ns
    assert child('-B') == '(0, 1)'
    assert snapshot == (path.read_bytes(), path.stat().st_mtime_ns)
    assert child() == '(0, 1)'
    with Session(module, source, domains) as s:
        reports = []
        cheap = [dict(r, x='10000', y='-10000') for r in rows]
        assert s.batch(cheap, report=reports) == [r['bias'] + '.0' for r in cheap]
        assert reports[-1].tier == 'fused'
        assert s.batch(rows, report=reports) == expected
        assert reports[-1].tier == 'rewrite' and s.searches == 0
    module.write_text('# changed')
    assert child() == '(1, 0)'
    with Session(module, source, dict(domains, bias=Domain(1, 1000))) as s:
        assert s.candidate is None
    for sink in ('str', 'json', 'csv', 'float64', 'float32', 'rational'):
        ref = graph.compile_numeric(source, policy='exact', destination=sink)
        for i in range(2):
            with Session(module, source, domains, destination=sink) as s:
                if not i and sink != 'str':
                    assert s.candidate is None
                assert s.batch(rows) == list(map(ref.reference, rows))
                if i:
                    assert s.hits == 1
                for bad in ({}, dict(rows[0], x='bad'), dict(rows[0], w='1')):
                    data = rows.copy()
                    data[0] = bad
                    assert outcome(s.batch, data) == outcome(
                        lambda seq: list(map(ref, seq)), data)
                assert s.batch([dict(r, w='1') for r in rows]) == list(
                    map(ref, [dict(r, w='1') for r in rows]))
                assert s.batch(rows) == list(map(ref, rows))
    db = sqlite3.connect(path)
    for bad in ('float(x)', 'float(w)/float(x)', '(', 'float(unknown)'):
        with db:
            db.execute('UPDATE searches SET candidate=?', (bad,))
        assert worker(module) == (1, 0)
    # Exact arithmetic still distinguishes the sign of zero.
    wide = {k: Domain(-4, 4) for k in 'abc'}
    data = [dict(a='-4', b='-4', c='4')] * 128
    for expr, result in ((F, '-0.0'), (E, '0.0')):
        with Session(module, expr, wide) as s:
            assert s.batch(data) == [result] * len(data)
    db.execute('BEGIN EXCLUSIVE')
    assert child() == '(1, 0)'
    db.rollback()
    with Session(module, source, domains) as s:
        key = s.key

    def count():
        return db.execute('SELECT batches FROM evidence WHERE program=?',
                          (key,)).fetchone()[0]

    snapshot = path.read_bytes()
    assert child() == '(0, 1)'
    assert path.read_bytes() == snapshot
    # Exercise concurrent additions to the same evidence row.
    # Remove only the search outcome to exercise concurrent learning.
    with db:
        db.execute('DELETE FROM searches WHERE program=?', (key,))
    before = count()
    procs = [subprocess.Popen([sys.executable, __file__, str(module), 'learn'],
                              stdout=subprocess.PIPE) for _ in range(4)]
    for p in procs:
        assert p.communicate()[0].strip() == b'learning' and p.returncode == 0
    assert count() == before + 4
    # Exit with an uncommitted SQLite transaction. The old plan must survive.
    subprocess.check_call([sys.executable, '-c',
        'import sqlite3,os,sys; d=sqlite3.connect(sys.argv[1]); '
        'd.execute("DELETE FROM evidence"); os._exit(0)', str(path)])
    assert count() == before + 4 and child() == '(1, 0)'
    assert db.execute('PRAGMA integrity_check').fetchone() == ('ok',)
    db.close()
    if os.name == 'posix' and os.geteuid():
        path.chmod(0o444)
        path.parent.chmod(0o555)
        try:
            snapshot = path.read_bytes()
            assert child() == '(0, 1)'
            assert snapshot == path.read_bytes()
        finally:
            path.parent.chmod(0o755)
            path.chmod(0o644)
    path.write_bytes(b'corrupt')
    assert child() == '(1, 0)'
    path.unlink()
    path.mkdir()
    assert child() == '(1, 0)'
    assert worker(None) == (1, 0)


def accumulate(module):
    _, expr, fields, data, _ = next(fixtures(False))
    data *= 2
    ref = list(map(graph.compile_numeric(expr, policy='exact'), data))
    for i in range(178):
        with Session(module, expr, fields) as s:
            assert s.batch(data) == ref
            assert s.searches == (i == 176) and s.hits == (i == 177)
    # No candidate is possible for a product of distinct fields.
    expr = 'float(a)*float(b)'
    fields = dict(a=Domain(10**16+1, 10**16+1), b=Domain(10001, 10001))
    data = [dict(a=str(10**16+1), b='10001')] * 128
    for i in range(2):
        with Session(module, expr, fields) as s:
            assert s.batch(data) == [str((10**16+1)*10001)+'.0'] * 128
            assert s.searches == (i == 0) and s.candidate == ''


if __name__ == '__main__':
    if len(sys.argv) > 2:
        with Session(Path(sys.argv[1]), source, domains) as s:
            data = [dict(r, w='1') for r in rows]
            assert s.batch(data) == list(map(s.plan, data))
            assert s.searches == 0
        print('learning')
    elif len(sys.argv) > 1:
        print(worker(Path(sys.argv[1])))
    else:
        with tempfile.TemporaryDirectory() as tmp:
            module = Path(tmp) / 'example.py'
            module.touch()
            accumulate(module)
            location(module).unlink()
            location(module).parent.rmdir()
            test(module)
        print('Persistence checks passed')
