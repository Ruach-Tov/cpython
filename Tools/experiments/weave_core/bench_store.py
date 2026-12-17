"""Optional host Python with Berkeley DB-backed dbm.ndbm. Read-only comparison."""
import subprocess
import os
import tempfile
import sys
from time import perf_counter_ns as now
from hashlib import sha256
from pathlib import Path
import csv


def run(root, size):
    import dbm.ndbm as bdb
    import sqlite3
    assert bdb.library == "Berkeley DB"
    sql = root / 'indexed.db'
    index = str(root / 'berkeley')
    keys = [sha256(str(i).encode()).hexdigest() for i in range(size)]
    value = b'(((float(x)+float(y))*float(w))+float(bias))'
    con = sqlite3.connect(sql)
    con.execute('CREATE TABLE plans(k TEXT PRIMARY KEY, v BLOB) WITHOUT ROWID')
    with bdb.open(index, 'n') as db, con:
        for key in keys:
            db[key] = value
            con.execute('INSERT INTO plans VALUES(?,?)', (key, value))
    con.close()

    def sqlite(key):
        return lookup(root, 'sqlite', key)

    def berkeley(key):
        return lookup(root, 'berkeley', key)

    writer = csv.writer(sys.stdout, lineterminator='\n')
    for i in range(101):
        key = keys[(i * 331) % size]
        for fn in (sqlite, berkeley)[::1 if i % 2 else -1]:
            start = now()
            result = fn(key)
            elapsed = now() - start
            assert result == value
            if i:
                writer.writerow([size, i, fn.__name__, 'warm', elapsed])
    for i in range(12):
        key = keys[(i * 331) % size]
        for mode in ('sqlite', 'berkeley')[::1 if i % 2 else -1]:
            pair = subprocess.check_output(
                [sys.executable, __file__, str(root), mode, key], text=True)
            first, full = pair.split()
            writer.writerow([size, i, mode, 'fresh', first])
            writer.writerow([size, i, mode, 'with_import', full])


def lookup(root, mode, key):
    if mode == 'sqlite':
        import sqlite3
        con = sqlite3.connect(root / 'indexed.db')
        try:
            return con.execute('SELECT v FROM plans WHERE k=?', (key,)).fetchone()[0]
        finally:
            con.close()
    import dbm.ndbm as bdb
    with bdb.open(str(root / 'berkeley'), 'r') as db:
        return db[key]


if __name__ == '__main__':
    if len(sys.argv) > 1:
        root, mode, key = sys.argv[1:]
        root = Path(root)
        start = now()
        if mode == 'sqlite':
            import sqlite3
        else:
            import dbm.ndbm
        first = now()
        result = lookup(root, mode, key)
        end = now()
        assert result == b'(((float(x)+float(y))*float(w))+float(bias))'
        print(end - first, end - start)
        sys.exit()
    if hasattr(os, 'sched_getaffinity'):
        os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    print('records,trial,store,phase,ns')
    for size in (1, 10000):
        with tempfile.TemporaryDirectory() as root:
            run(Path(root), size)
