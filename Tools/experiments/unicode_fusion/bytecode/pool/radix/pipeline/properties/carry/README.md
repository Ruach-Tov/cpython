# Carry ASCII character information through deferred joins

This is an opt-in native experiment on GIL Pipeline 3.16. The producer
holds strong references to an exact tuple and separator. It combines a
128-bit possible alphabet with bitwise OR. Exact strings need one scan
during planning. Standard numeric spellings use precomputed supersets.
Child plans contribute two words without rendering. Include the separator
only between fields. Each ASCII exclusion test is constant time after
planning. This describes character presence only, never order or context.

```python
from _properties import defer, policy, eager
html = policy("&<>\"'")
fields = (17, "Café 🐈", 2.125)
row = defer(" ", fields)
if row is None:
    row = eager(" ", fields)
safe = html(row) or html(str(row))
```

A true proof can skip checking the output. False means unknown, including
when an exponent is possible but absent. If output is required, str(plan)
renders once and retains it. The existing bound Rich translator accepts
plans, checks live table coverage and still returns str. The previous
MarkupSafe adapter preserves the Markup wrapper. Neither application is
rewritten automatically. No change to str, the extension ABI or default
interpreter behavior.

Only exact strings, exact floats, integers fitting C long, bool, None and
plans are admitted. Unsupported fields and depth over 32 return None
without conversion. Invalid separator or container types raise TypeError.
An explicit plan retains all inputs and cached results until released.
Nested rendering uses intermediate strings. Deferred conversions may
delay resource errors. This is no substitute for arbitrary Python str
objects or for context-sensitive escaping.

## Measurement

Each timing includes constructing the producer from a ready input tuple.
The [harness](bench.py) unrolls one to eight distinct policies. Query
returns exact absence answers, output includes the final string too.
Rich uses the bound control-code translator on synthetic joined fields
and checks the result against Rich. These are kernels, not app timings.

* [First](first/summary.csv) and [repeat](repeat/summary.csv) compare
  eager conversion, join and scans with a new plan and carried proofs.
  On an inconclusive proof, query the rendered text for an exact answer.
* [Previous](previous/summary.csv) and [reverse](reverse/summary.csv)
  compare the existing excludes API called separately per policy against
  the plan. Both use the same extension build. Only proven clean cases
  are compared here. Neither needs output in query mode. The new API
  also avoids the old general argument parsing and padding checks.
* Each cell is the median of five per-CPU median base/carry ratios,
  ten alternating process CPU time pairs per CPU. Reverse CPU order
  on the second sweep. Low and high are CPU ranges, not confidence
  intervals. [Per-CPU medians](medians.csv) include times in ns.
  Allocation columns are requests and cumulative requested bytes per
  operation in separate batches of 100, not peak live memory.

| Input and demand | Comparator | First | Repeat |
| --- | --- | ---: | ---: |
| 32 integers, four queries | Previous | 4.91 | 4.65 |
| 32 floats, four queries | Previous | 4.27 | 4.54 |
| Mixed row, four queries | Previous | 3.24 | 3.49 |
| 32 integers, four queries plus output | Eager | 1.21 | 1.24 |
| Mixed row, four queries plus output | Eager | 0.92 | 0.91 |
| 4096 ASCII characters plus separator and b, one query plus output | Eager | 0.51 | 0.51 |
| Same, four queries plus output | Eager | 2.03 | 1.87 |
| Same, eight queries plus output | Eager | 4.34 | 3.88 |
| Dirty prefix and 32 integers, four queries plus output | Eager | 0.72 | 0.76 |

Skipping all float formatting makes the one-query case 123–134 times
as fast as eager, but only 1.84–1.89 times as fast as the previous prover.
The plan costs one extra 64-byte allocation on this build. For 32 floats
without output that replaces 66 eager requests for 3306 bytes, while
the previous prover needed no allocation. With required output, prefer
direct scans for short or single-use cases. Long clean text breaks even
near two consumers here. Early dirty characters favor scanning.

## Reproduce

Start in properties with W pointing to the Pipeline executable and
PYTHONPATH including _requests, tabulate and the Rich/MarkupSafe holdouts.
Use a host with CPUs 1 through 5 available.

```bash
bash build.sh
export PYTHONPATH="$PWD:$PWD/policies:$PWD/carry:$PYTHONPATH"
"$W" -X dev -m unittest test_properties test_padding test_policy test_carry
cd carry
bash run.sh
```
