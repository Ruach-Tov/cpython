# Proving character absence before rendering

This experiment adds a reusable C query to [Weave Pipeline](../README.md).
The query is independent of tabulate, regexes and terminal conventions.
The consumer rewrite is manual and opt-in. No application, installed
library or interpreter files are changed.

```python
from _properties import excludes

assert excludes("\x1b\r\n", "\t", ["Price"], [[1.0], [2.5]])
assert excludes(",\"\r\n", "", [], [[-1.25]])  # CSV quoting triggers
assert not excludes("e", "", [], [[1.0]])     # exponent possible
```

The model is a separator join of str(v) for every field in prefix, then
every field in rows in order. True proves none of the requested ASCII
characters occurs. False means unknown. Never infer a match from False.
For an exact float, intersect the query with the alphabet of Python's
ordinary float spelling, including exponent, infinity and NaN. Account
for signs on decimal integers. Check exact str directly. None and bool
have fixed spellings. Compose absence by conjunction over fields and
each separator actually used. Empty rows contribute no fields.
This answers a question about the current inputs. No results are cached.

Exact lists and tuples only, GIL only, no user calls inside the traversal.
Unknown conversions, bytes, subclasses, non-ASCII queries, integers
outside C long and estimated output above 16 Mi characters decline the
proof. The size bound is conservative. This is not a proof of resource
availability. Skipping allocations can change MemoryError and GC timing.
The model does not apply to arbitrary format specs or locale formatting.

## First consumer

[The profile](../screens/README.md) showed that the pinned tabulate
0.9.0 printer joins a preliminary text just for two predicates.
Every alternative of its ANSI regex requires ESC. Multiline detection
requires CR or LF. The [adapter](adapter.py) checks the source hash and
compiles the control and candidate in fresh modules in separate workers.
On success it sets has_invisible to False and substitutes empty text for
the remaining conditional multiline check. Otherwise the full original
join and searches run, preserving matches spanning cells and order of
custom conversions. This assumes ordinary unmodified library bindings,
no concurrent mutation, no tracing equivalence and no observable
dependence on frame locals. The printer itself is unchanged.

[Verification](verify.py) observed 1,809 preliminary conversions including
1,443 float conversions in the control, zero in the candidate, and 1,805
display formatting calls in each. Output matches the frozen CLI digest.

## Measurement

[First run](summary.csv) and [reverse CPU order](repeat/summary.csv)
compare the same GIL Pipeline executable with and without the rewrite.
Each run uses five CPUs, one pair of resident workers per CPU timed
serially in alternating order for twelve rounds. Ratios are medians of
per-CPU median paired process-time ratios. Low and high are extrema of
CPU medians, not confidence intervals. Absolute time columns are
separate medians. Allocation requests and requested bytes come from
separate MEM and OBJ probes, not peak memory. Energy was not measured.

* Full schedule including arguments, calculation, tabulation, stdout
  capture and encoding improved 1.211x and 1.161x. All ten CPU medians
  exceeded 1.10x. Median requests fell by 3,637 and bytes by 283,931.
* Isolated preflight on captured normalized rows improved 171x and
  166x, with 3,639 requests falling to zero. This isolates both original
  searches versus the proof returning both answers. The actual adapter
  can still run the multiline helper on empty text.
* Small is one row. Mixed is 64 clean rows with text and numbers.
  Dirty ends in ANSI plus newline and forces fallback. Ranges cross
  parity in the repeat for all three. No reliable speedup claimed there.

## Next consumers

For dynamic alignment, lower recognized format construction to a shared
descriptor with fill, direction, presentation and a width operand. Bind
the width once per stable column or read it at execution. The set of
possible output characters is bounded by the input plus the fill.
Preserve the original expression for fallback, guard exact types,
and keep minimum width distinct from truncation. Trimming can only remove
characters. Nested joins add their separators. These are transfer rules
for future compiler work, not yet automatic lowerings.

## Reproduce

Use the [printer dependencies](../../inputs/README.md), _requests and
[Pipeline build](../README.md) with the corresponding PYTHONPATH.
W is the absolute path to the in-tree Weave python executable.

```bash
set -e
export W="$PIPELINE" WEAVE_MODE=indexed PYTHONHASHSEED=1 CACHES="$(mktemp -d)"
bash build.sh
"$W" -X pycache_prefix="$CACHES/w" -X dev test_properties.py
"$W" -X pycache_prefix="$CACHES/w" verify.py
mkdir -p repeat
for i in 1 2 3 4 5; do python3 bench.py "$i" > "cpu-$i.csv"; done
for i in 5 4 3 2 1; do python3 bench.py "$i" > "repeat/cpu-$i.csv"; done
python3 report.py .
python3 report.py repeat
```

Seven tests passed under development mode and again with ASan and UBSan
on the extension alone (leak detection disabled). Tests include 10,000
random binary64 bit patterns, 300 table comparisons, a hyperlink spanning
cells, custom conversion order, and Python's integer digit limit.
