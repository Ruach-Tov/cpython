# Dispatch by remaining policy mask

This is an opt-in extension of the [packed join](../README.md). The caller
supplies up to eight ASCII trigger sets. The compiler chooses a search
operation for each reachable remaining mask. It is a structural heuristic,
not a proof of the fastest implementation. No interpreter defaults change.

```python
import _properties as p
from pack_cases import rules

classify = p.pack(tuple(map(p.policy, rules)), 'dispatch')
states = p.states(classify)
assert states[0xc0] == ('pair', 58, 61)   # colon and equals
assert states[0x80] == ('byte', 58, 58)   # colon
assert states[0][0] == 'done'
hits, text = classify('', ('"\x1b\t%' + 'a'*252 + '=' + 'a'*32511 + ':',))
assert hits == 255
```

## Exact reachability and action selection

For character c, let T[c] be the OR of rule bits triggered by c. The
transition from remaining mask M is M & ~T[c]. Start at all rules pending.
Every change decreases the unsigned mask. A descending traversal therefore
computes the exact closure. The [compiler](compile.h) groups characters
by equal T[c], storing counts and endpoints for each group. Adjacent
characters need not belong to the same group. A range search is legal
only when all characters in the range clear the same remaining bits.

Three bytes per index hold an operation and two ASCII endpoints. This
adds 48 bytes for four policies or 768 bytes for eight, beyond the 136
bytes of existing lookup and singleton metadata. These are payload sizes,
excluding Python objects. Queries on the classifier use no heap-allocated
state table per call. Unreachable entries stay zero. Empty policies can
produce a done state with unset bits. No positive hit is invented.

| Rules | Reachable | Packed | Pair | Byte | Done | Unreachable |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| First four | 12 | 10 | 0 | 1 | 1 | 4 |
| All eight | 160 | 144 | 10 | 5 | 1 | 96 |

The [census](states.csv) gives a shortest witness for every reachable
state using independent breadth-first search. The standard rules never
select a range. A separate digit rule exercises this path. Tests also
cover eight independent rules with all 256 states reachable, empty and
duplicate policies, overlaps, and every possible input byte.

## Runtime

The [executor](execute.h) uses the existing automatic scan/copy choice.
On eligible AVX-512 VBMI/BW runs of at least 256 bytes it uses the table
to choose a byte search, two comparisons, an unsigned range test, packed
lookup or completion. Pair matches retain both masks even if the same
block triggers both. Processing a singleton without copying uses memchr.
Wide data, short runs, tails and portable builds retain the existing
packed behavior. They share the same compile-time table and exact results.

The first packed probe checks one 64-byte block. Without progress,
subsequent checks group up to 1024 bytes. Pair and range kernels search
up to 512 bytes before resuming grouped packed checks on a quiet suffix.
The sizes are experimental. Completion skips the remainder of a scan or
copies the remainder of a required output. Only the eight-bit hits value
and resulting string cross the Python call boundary.

## Measurement

Use the [parent build](../README.md) and the matching GIL Pipeline 3.16
interpreter. From properties with _requests and the holdout dependencies

```bash
bash build.sh
export PYTHONPATH="$PWD:$PWD/policies:$PWD/carry:$PWD/carry/copy:$PWD/carry/copy/mask:$PWD/carry/copy/mask/dispatch:$PYTHONPATH"
"$W" -X dev -m unittest test_properties test_padding test_policy test_carry test_copy test_pack test_states
cd carry/copy/mask/dispatch
bash run.sh
```

[Harness](measure.py), [first sweep](summary-0.csv), [reverse sweep](summary-1.csv).
Random order within ten matched process CPU rounds per pinned CPU,
five CPUs, two sweeps in opposite CPU order. Ratios above one favor
dispatch. Medians of paired ratios are aggregated by CPU, with CPU
extrema as descriptive ranges. Individual time columns are separately
aggregated medians in ns. Setup starts from compiled policies and includes
releasing the classifier. Timed calls include returning the same text
and bit mask verified against Python. The scan joins a singleton exact
str. Copy appends a space and b. These synthetic kernels on a shared VM
do not measure whole applications. [Pilot](pilot/summary-0.csv) uses a
character loop per state. [Unbounded](unbounded/summary-0.csv) groups
events but continues pair and range searches over the entire suffix.

## Findings

For the staged eight-rule example at the top of this page the initial
prefix leaves only colon and equals. Equals at offset 256 leaves just
colon. Colon halfway through settles all queries. The 64 KiB scan
took 391 and 425 ns in the two sweeps. The 64 KiB results below
compare the new strategy with each prior strategy separately.

| Workload | vs Auto | vs Probe | vs Retire |
| --- | ---: | ---: | ---: |
| Staged scan | 2.87 / 2.76 | 2.80 / 2.82 | 1.05 / 0.98 |
| Staged with copy | 0.95 / 0.99 | 1.05 / 0.97 | 0.94 / 0.90 |
| First quote one quarter through, scan | 1.19 / 1.23 | 1.24 / 1.35 | 1.08 / 1.09 |
| Two candidates, neither present, scan | 0.91 / 0.92 | 0.95 / 0.92 | 1.39 / 1.41 |
| Four clean rules, scan | 0.89 / 0.93 | 0.93 / 0.88 | 1.39 / 1.52 |

For the two absent candidates the unbounded version was only 0.78 / 0.56
relative to Probe. Grouping equivalent characters reduced eight-rule
setup from about 30–32 microseconds to 3.52–3.62 microseconds. Probe
setup was 1.02–1.11 microseconds. On repeated staged scans that difference
is recovered in roughly four calls, using separate time medians. There
is no reliable payoff versus Retire on that case. These comparisons
include both the dispatch table and changed progress-check frequency.
They cannot isolate the cost of table lookup. Keep dispatch opt-in.
