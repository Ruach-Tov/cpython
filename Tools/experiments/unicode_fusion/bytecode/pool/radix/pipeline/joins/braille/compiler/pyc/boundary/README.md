# Length without materializing the trimmed string

The opt-in compiler recognizes len(x.strip()), lstrip and rstrip, including
explicit None or a one-character literal. It loads len before evaluating x.
For the interpreter's original len and exact str, [the helper](../boundary.c)
returns the distance between surviving boundaries. Default whitespace
uses Python's Unicode predicate. An explicit space matches only U+0020.
Other receivers or length callables invoke the method and then the saved
callable. Dynamic arguments and larger character sets stay in Python.

This uses private CPython headers. Reserve the _weave_ namespace in
trusted modules. Injected globals, introspection, tracing, temporary
reference lifetimes and allocation failure behavior can differ.
The helper still costs a global lookup and native call. In particular
a clean short string already gets reused by CPython.

## Measurements

Identical warmed GIL Pipeline 3.16 interpreter for both methods. Control
uses the original smushAmount code compiled from the same pyfiglet file
with live module globals. No source edits to pyfiglet. The replay includes
the surrounding arithmetic and list construction for 708 captured pairs.
16 frames match the frozen digest. Both queries fired on every pair.
Times use process CPU, alternating order for 16 pairs per pinned CPU.
Each entry gives median original/fused time across five CPU medians
and their range. These are descriptive ranges, not confidence intervals.
Raw times in summaries are pooled separately. The repeat reverses CPU
order with a fresh cache. Shared host activity can affect timings.

| Case | First sweep | Repeat |
| --- | --- | --- |
| Entire FIGlet render with encoding | 1.00 (0.89–1.13) | 1.04 (0.90–1.14) |
| Captured pairs | 1.31 (1.24–1.41) | 1.35 (1.26–1.40) |
| Clean abc | 0.85 (0.83–0.90) | 0.90 (0.84–0.93) |
| Three retained, two spaces trimmed | 1.33 (1.24–1.44) | 1.37 (1.18–1.48) |
| 4096 retained, one trimmed | 2.34 (2.28–2.73) | 2.30 (2.05–2.40) |
| One retained, 4096 trimmed | 16.34 (15.23–18.53) | 15.65 (14.98–16.16) |

Across 16 rendered frames, requests fell from 6461 to 5811 and
cumulative requested bytes from 533927 to 500952. These are allocator
requests including output collection, not peak memory or energy.
No reliable overall timing improvement. Investigate the cost of the
helper on clean inputs before broader deployment. The long-trim
control still scans linearly and saves no allocation requests.

## Replay

Follow the [parent setup](../README.md), including _requests and screen
dependencies. With CPUs 1 through 5 available, from the parent directory

```bash
export PYTHONPATH="$PWD:$PYTHONPATH"
cd boundary
for i in 1 2 3 4 5; do
    "$W" -X pycache_prefix="$CACHES/first" bench.py "$i" > "cpu-$i.csv"
done
"$W" bench.py > summary.csv
cd repeat
for i in 5 4 3 2 1; do
    "$W" -X pycache_prefix="$CACHES/second" ../bench.py "$i" > "cpu-$i.csv"
done
"$W" ../bench.py > summary.csv
```
