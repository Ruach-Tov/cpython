# Remembering an exact arithmetic plan across interpreters

This opt-in experiment extends the [batch selector](TIERS.md) on the GIL
build. An application supplies a stable source module and batches of exact
integer polynomial data. Ordinary imports, bytecode and float semantics
stay unchanged. Build the [operand extensions](OPERANDS.md#reproduce) first.

```python
from egraph_cases import fixtures
from persistent_plan import Session

_, expression, domains, rows, _ = next(fixtures(False))
with Session(__file__, expression, domains) as plan:
    decisions = []
    answers = plan.batch(rows * 2, report=decisions)
    print(plan.path, plan.status, decisions[-1], plan.searches, plan.hits)
```

Use one session per stable expression, preferably across many batches.
Pass None as the module for memory-only operation. Use the context manager
to commit learning on successful exit. The caller must keep input batches
stable during execution. This is a single-thread session.

## What survives

For example, a module with cache path
`__pycache__/example.cpython-316.pyc` gets a sibling directory
`example.cpython-316.weave/` containing `plans.sqlite3`. The path follows
importlib's cache prefix and optimization flags. With -B or
PYTHONDONTWRITEBYTECODE the store only opens existing databases read-only.
Missing SQLite or an inaccessible store leaves the session in memory.
A locked store can wait up to 50 ms per busy operation. Failed commits
lose evidence. Deleting the companion directory between runs resets it.

The [store](persistent_plan.py) has three tables. Programs identifies the
source file digest, exact expression, ordered field domains including steps
and signed zero, destination, cache tag, optimization level and version.
Evidence adds session deltas with a transactional upsert. Searches records
a candidate expression or the empty string for a bounded search that found
no useful alternative. Search outcomes settle learning for that key.
Subsequent sessions still sample for dispatch but skip counter writes.
Change VERSION when the search policy, proof contract or schema changes.
Old keys have no automatic eviction. Use a trusted, private cache directory.
It contains expressions and domain bounds, with no input rows or answers.

Each fresh session parses a candidate under the restricted grammar, checks
the operation set, reconstructs the polynomial and verifies zero signs
and bounds before binding. Every substitution still needs the native row
guard. A bad candidate cannot grant permission to rewrite. Sampling an
ineligible batch can suppress the rewrite without discarding it. The next
batch is sampled afresh. Negative results persist until the key changes.

## A decision that crossed a process boundary

The [stream test](stream_persistence.py) launched 178 separate interpreters,
each handling 1,024 rows of the same cubic. Each forecast contributed
30,720 ns. After 176 batches the total was 5,406,720 ns. Process 177
crossed the 5,415,000 ns search budget. Process 178 reused Horner's form
without a search. Each result was checked against a separate integer formula.

The cumulative estimate is a heuristic for recurrence. Past executions
cannot recover a future cost. This first policy has no decay, estimate of
remaining lifetime or charge for SQLite overhead. In particular it learns
a plan for the small cubic even though reopening it costs too much.

## Timing the full batch

Median wall times in ms on the development host, nine fresh processes per
case and mode on one pinned CPU, rotating order and varying hash seeds.
The ordinary comparison uses the existing three-tier Weave selector.
Cold creates a new database. Reuse reads a previously learned rewrite.
Warm is the median of per-process medians of five further batches inside a
second open session after one untimed batch, for the reuse group only.

| Workload | Ordinary | Cold | Reuse | Warm | Paired ordinary / reuse (min–max) |
|---|---:|---:|---:|---:|---:|
| Residual, 1,024 | 2.895 | 3.815 | 3.088 | 0.223 | 0.952× (0.835–1.404) |
| Cubic, 1,024 | 1.429 | 2.644 | 2.636 | 0.242 | 0.549× (0.444–0.624) |
| Cubic, 262,144 | 63.194 | 63.172 | 57.267 | 56.005 | 1.062× (0.716–1.368) |

The first three columns include planning, execution and the output list,
plus store setup, proof and close where applicable. Process startup,
explicit module imports, fixture creation and result checks are excluded.
Lazy imports during execution are charged. Inputs repeat the 512-row
cubic fixture. The module used for hashing was empty. Large source files
can cost more. Storage used the host temporary directory. These ranges
describe observations. They provide no confidence bounds. The large cubic
has a promising median with substantial variation. The warm column also
benefits from already loaded extensions and a bound plan.

The [initial run](persistence_uri.csv) took 17.114 ms to reuse the residual.
cProfile traced the delay to Path.as_uri importing urllib.request, HTTP and
email machinery. Passing a filesystem path directly to SQLite reduced the
median to [3.329 ms](persistence_path.csv). Skipping writes for settled
plans gave the [final measurements](persistence.csv). These successive
runs were exploratory. The two smaller cases do not justify automatic
enablement. A next experiment should compare against an already bound
in-memory selector and charge for the entire learning period.

## Reproduction

Run from this directory using the interpreter and environment from the
operand build. Use a writable temporary directory and enable bytecode writes
for the parent test process.

```bash
"$W" check_tiers.py
"$W" check_tier_streams.py
"$W" check_persistence.py
"$W" stream_persistence.py
"$W" bench_persistence.py > local-persistence.csv
```

The [checks](check_persistence.py) cover six destinations, malformed and
out-of-domain rows, distribution shifts, changed source and assumptions,
negative search, redirected caches, no-write flags, four writers, interrupted
transactions, locks, corrupt data and read-only permissions on non-root POSIX.
The [benchmark](bench_persistence.py) also checks each result list.
