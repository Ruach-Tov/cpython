"""Opt-in exact polynomial learning. One session per stable expression."""
from hashlib import sha256
from importlib.util import cache_from_source
from pathlib import Path
import sys

import tier_plan as tier
from numeric_prover import _prove_compiled

try:
    import sqlite3
except ImportError:
    sqlite3 = None


# Bump when the search rules, grammar, cost model or storage contract changes.
VERSION = 1
SCHEMA = (
    """CREATE TABLE IF NOT EXISTS programs(
        id TEXT PRIMARY KEY, assumptions TEXT NOT NULL)""",
    """CREATE TABLE IF NOT EXISTS evidence(
        program TEXT PRIMARY KEY REFERENCES programs(id),
        batches INTEGER, rows_seen INTEGER, samples INTEGER,
        accepted INTEGER, promotions INTEGER, forecast_ns INTEGER)""",
    """CREATE TABLE IF NOT EXISTS searches(
        program TEXT PRIMARY KEY REFERENCES programs(id),
        candidate TEXT NOT NULL)""",  # Empty means bounded search declined.
)


def location(module):
    """Follow the interpreter's cache prefix, ABI and optimization level."""
    cache = Path(cache_from_source(str(Path(module).absolute())))
    return cache.with_suffix('.weave') / 'plans.sqlite3'


def supported(plan):
    return (plan.native_spec and len(plan.code) <= 31
            and all(op in ('FLOAT', 'ADD', 'MUL') for op, _ in plan.code))


class Session:
    """Use as a context manager. Flush deltas once per successful session."""

    def __init__(self, module, source, domains, *, destination='str'):
        self.source = source
        self.plan = tier.graph.compile_numeric(source, policy='exact',
                                               destination=destination)
        self.fields = domains
        self.db = self.path = self.fn = self.candidate = None
        self.searches = self.hits = self.credit = 0
        self.dirty = False
        self.delta = [0] * 6
        self.enabled = False
        self.status = 'unsupported'
        if not supported(self.plan) or type(domains) is not dict:
            return
        keys = self.plan.native_spec[1]
        if any(type(domains.get(k)) is not tier.Domain for k in keys):
            return
        self.fields = {k: domains[k] for k in keys}
        self.enabled = True
        self.status = 'memory'
        if sqlite3 is None or module is None:
            return
        try:
            self.path = location(module)
            digest = sha256(Path(module).read_bytes()).hexdigest()
            assumptions = tuple((k, d.lo, d.hi, d.step, d.negative_zero)
                                for k, d in self.fields.items())
            self.spec = ascii((VERSION, sys.implementation.cache_tag,
                               sys.flags.optimize, digest, 'exact', destination,
                               source, assumptions))
            self.key = sha256(self.spec.encode()).hexdigest()
            self._open()
        except (OSError, ValueError, NotImplementedError, sqlite3.Error):
            self._discard()

    def _open(self):
        if sys.dont_write_bytecode:
            if not self.path.is_file():
                return
            mode = 'ro'
        else:
            if not self.path.parent.is_dir():
                self.path.parent.mkdir(parents=True, exist_ok=True)
            mode = 'rwc'
        # Path.as_uri imports urllib.request (including HTTP and email parsers)
        # on this build. SQLite accepts a path directly for ordinary opens.
        if mode == 'ro':
            import os
            if os.name == 'posix':
                from urllib.parse import quote_from_bytes
                uri = 'file://' + quote_from_bytes(os.fsencode(self.path))
            else:
                uri = self.path.as_uri()
            self.db = sqlite3.connect(uri + '?mode=ro', uri=True, timeout=0.05)
        else:
            self.db = sqlite3.connect(self.path, timeout=0.05)
        db = self.db
        db.execute('PRAGMA trusted_schema=OFF')
        self.status = mode
        # Try the projection first. A settled hit needs no schema writes.
        try:
            row = db.execute("""
                SELECT e.forecast_ns, s.candidate FROM programs p
                JOIN evidence e ON e.program=p.id
                LEFT JOIN searches s ON s.program=p.id
                WHERE p.id=? AND p.assumptions=?""",
                (self.key, self.spec)).fetchone()
        except sqlite3.OperationalError as exc:
            if mode != 'rwc' or not str(exc).startswith('no such table:'):
                raise
            for sql in SCHEMA:
                db.execute(sql)
            return
        if row:
            credit, text = row
            if type(credit) is int and credit >= 0:
                self.credit = credit
            if type(text) is str and len(text) <= 4096:
                self.candidate = text

    def _restore(self):
        # Never execute database contents. Parse the restricted grammar first.
        try:
            p = tier.graph.compile_numeric(self.candidate, policy='exact',
                                           destination=self.plan.destination)
            if not supported(p):
                return None
            q = _prove_compiled(self.plan, p, self.fields)
            if q.selected or (q.safe and q.after[-1].status == tier.NATIVE
                              and len(p.code) < len(self.plan.code)):
                return q.bind(burst='fused')
        except (SyntaxError, ValueError, TypeError, KeyError, OverflowError,
                RecursionError):
            pass
        return None

    def select(self, note, n):
        observations = (1, n, note.samples, note.accepted, note.promotions,
                        note.forecast_ns)
        for i, value in enumerate(observations):
            self.delta[i] += value
        # Past savings are evidence of recurrence, never revenue already earned.
        # Recheck the present distribution even for an in-memory plan.
        if not note.forecast_ns or note.accepted * 8 < note.samples * 7:
            note.reason = 'insufficient current demand'
            return None
        if self.candidate == '':
            note.reason = 'previous search declined'
            return None
        if self.candidate is not None:
            if self.fn is None:
                self.fn = self._restore()
            if self.fn is not None:
                self.hits += 1
                note.tier, note.reason = 'rewrite', 'reuse proved plan'
                note.expression = self.candidate
                return self.fn
            self.candidate = None
        if self.credit + self.delta[-1] <= note.budget_ns:
            note.reason = 'accumulating evidence'
            return None
        self.searches += 1
        self.fn, self.candidate = tier.alternative(self.source, self.fields, self.plan)
        self.dirty = True
        if self.fn is None:
            note.reason = 'search declined'
        else:
            note.tier, note.reason = 'rewrite', 'search'
            note.expression = self.candidate
        return self.fn

    def batch(self, rows, *, report=None):
        fn, note = tier._choose(self.plan, self.source, self.fields, rows,
                                self if self.enabled else None)
        if report is not None:
            report.append(note)
        return list(map(fn, rows))

    def _discard(self):
        if self.db is not None:
            self.db.close()
            self.db = None
        self.status = 'memory'

    def __enter__(self):
        return self

    def __exit__(self, exc, value, tb):
        if self.db is None:
            return
        try:
            # Once search has settled, further counters cannot change that
            # decision. Keep sampling for dispatch, without dirtying the DB.
            learning = self.dirty or self.candidate is None
            if (learning and exc is None and self.delta[0] and not sys.dont_write_bytecode
                    and self.status == 'rwc'):
                self.db.execute('PRAGMA foreign_keys=ON')
                with self.db as db:
                    db.execute('INSERT OR IGNORE INTO programs VALUES (?,?)',
                               (self.key, self.spec))
                    db.execute("""
                        INSERT INTO evidence VALUES (?,?,?,?,?,?,?)
                        ON CONFLICT(program) DO UPDATE SET
                            batches=batches+excluded.batches,
                            rows_seen=rows_seen+excluded.rows_seen,
                            samples=samples+excluded.samples,
                            accepted=accepted+excluded.accepted,
                            promotions=promotions+excluded.promotions,
                            forecast_ns=forecast_ns+excluded.forecast_ns
                        """, (self.key, *self.delta))
                    if self.dirty:
                        db.execute('INSERT OR REPLACE INTO searches VALUES (?,?)',
                                   (self.key, self.candidate))
        except sqlite3.Error:
            self.status = 'memory'
        finally:
            self.db.close()
            self.db = None
