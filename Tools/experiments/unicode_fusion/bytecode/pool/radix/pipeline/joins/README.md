# Recognizing a nested join with per-row trimming

This opt-in experiment lowers a return expression in trusted Python source
during AST compilation. The [recognizer](recognize.py) matches the form

```python
return '\n'.join([''.join(row).rstrip() for row in rows])
```

Both separators may be arbitrary string literals. The row variable can
have any name. The single synchronous comprehension must have no filter
and pass the variable directly to the inner join. The rstrip has no
arguments. The input expression is evaluated once. A failed native guard
runs the original comprehension with that input. The chart source is
unchanged and has one detected site. No package names or line numbers
are used for matching. This is a separate compiler pass in an experimental
loader. Normal CPython imports do not run it.

## Execution

[The native helper](joins.c) accepts only exact list or tuple containers
and exact string cells in a GIL build. The sentinel None means decline.
It never iterates user objects, calls cell methods or writes to the input.
Other shapes, including generators and subclasses, keep Python's
conversion order on fallback. A late type miss can cost an extra walk.
The transformation assumes ordinary module globals, no concurrent
mutation and no frame inspection. It introduces temporary locals and a
helper global. Reference lifetimes, identity, resource failures, tracing
and traceback details can differ. Do not use this to run untrusted code.

A reverse walk per row finds the retained length, counting separator
pieces in the same order as cells. It stops discarding whitespace at
the first significant code point, respecting Unicode whitespace even
across empty cells and separators. It computes the storage width from
the retained characters including outer separators. One length per
row fits on the stack through 64 rows, then uses a heap array. A forward
walk copies only retained prefixes into one final Python string.

For an empty inner separator, consecutive references to the same
one-character string become a run in both passes. A cost guard samples
16 adjacent pairs in up to three rows of at least 32 cells among the
first, last and middle rows. If fewer than a quarter of sampled pairs
are identical, it declines. This heuristic was selected after observing
a regression on alternating symbols. It is not a semantic proof or a
guarantee of speed on unseen inputs.

## Measurement

[First guarded sweep](summary.csv) and [reverse-order repeat](repeat/summary.csv)
compare original and transformed code in the same warmed Pipeline interpreter.
Chart includes plotting and UTF-8 encoding of the frozen 16 frames.
Expression uses their captured input grids and returns strings. Each timed
pair alternates order over 16 rounds per CPU across five CPUs. Ratios are
the median of per-CPU medians of paired process CPU times. Low and high
are CPU median extrema, not confidence intervals. Separate time medians
need not give the paired ratio. MEM and OBJ counts and cumulative requested
bytes are from a separate batch per process, per frame including collection.
No RSS or power measurements. The shared host was noisy.

Development summaries show the [first two-pass implementation](simple/summary.csv),
[initial run handling](first/summary.csv) and [run handling without the
cost guard](unguarded/summary.csv). The early sweeps used fewer complete
chart repetitions and overlapped other work. Only the guarded version
is supplied as the final implementation.

## Replay

Use the [Pipeline](../README.md) GIL build and the screen dependencies
including the _requests extension. W is the absolute interpreter path.
Run here with assertions enabled.

```bash
set -e
export W="$PIPELINE" WEAVE_MODE=indexed PYTHONHASHSEED=1 CACHES="$(mktemp -d)"
bash build.sh
"$W" -X pycache_prefix="$CACHES/w" -X dev test_joins.py
for cpu in 5 4 3 2 1; do "$W" -X pycache_prefix="$CACHES/w" bench.py "$cpu" > "cpu-$cpu.csv"; done
"$W" -X pycache_prefix="$CACHES/w" bench.py > summary.csv
cd repeat
for cpu in 1 2 3 4 5; do "$W" -X pycache_prefix="$CACHES/w" ../bench.py "$cpu" > "cpu-$cpu.csv"; done
"$W" -X pycache_prefix="$CACHES/w" ../bench.py > summary.csv
```

Six tests passed in development mode and with ASan and UBSan on the
extension alone (leak detection off). Includes 12,000 random nested joins,
300 wide grids, Unicode whitespace, custom iteration and errors, AST misses
and chart variants. All frozen chart digests matched.
