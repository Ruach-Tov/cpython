# When to check a numeric proof

The [prover](NUMERIC_PROVER.md) establishes that a particular alternative
is safe within a domain and can stay native. That leaves a scheduling
question. How much should we spend checking that domain when the original
calculation might be cheap too?

## Use an event the evaluator already observes

Run the original until it would leave native arithmetic. Only then check
the domain. A match restarts the row using the proved form on a validated
snapshot. A miss resumes arbitrary precision at the original program counter
with its live stack intact. A result that merely needs output conversion
does not trigger the guard.

After two consecutive successful rescues, check the next two rows early.
If the next original evaluation also needs rescue, extend that window to
6, then 14, then 30 rows. Reset on a guard miss or a cheap original
completion. This bounds stale early checks after a shift to entirely cheap
rows. Periodic patterns can still bias sampling. The policy uses no clock
or duplicate full executions to train itself. Every use of the alternative
still requires the full guard.

```python
from numeric_prover import Choice, optimize
import _numeric_adaptive

plan = optimize(source, domains)
run = plan.bind(burst="auto") if isinstance(plan, Choice) else plan
for row in rows:
    result = run(row)
if isinstance(plan, Choice):
    print(_numeric_adaptive.stats(run))
```

The counters distinguish original native completions, late rescues, early
matches and missed guards. An early miss can also count as a native completion.
History belongs to one bound callable. The [scheduler](adaptive.h) retains
no rows. This opt-in experiment requires the GIL build and exact polynomial
plans. The default bind behavior is unchanged.

## Measurement

Use the same two synthetic families as the prover. The mixed cases replace
some expensive products by exact cancellations inside the proof domain.
“Every N” places an expensive row at every Nth position starting at zero.
Phases alternate 256 expensive and 256 cheap rows. Random uses a fixed
seed and 10% probability per row. Misses replace a with 1.

Controls include both previous call paths and two direct native calls
through the same evaluator as auto. In the CSV, -1 runs the original
directly and -3 always checks early. Zero checks only upon promotion
and 3 checks three rows early after each rescue. A separate one-CPU
[development sweep](adaptive_sweep/sweep.csv) explored fixed windows
before implementing auto and adding the direct early control and random case.

Times are first-run medians in ns/row. Both speedups compare auto to the original Weave graph.

| Case | Original | Prior guard | Direct original | Direct guard | Late only | Auto | Run 1 | Run 2 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| products | 13721 | 429 | 13447 | 320 | 407 | 330 | 41.463× | 43.9× |
| products miss | 237 | 332 | 159 | 248 | 157 | 153 | 1.553× | 1.597× |
| cancel | 276 | 413 | 189 | 294 | 187 | 189 | 1.478× | 1.442× |
| every 2 | 6853 | 423 | 6692 | 303 | 300 | 303 | 22.23× | 22.768× |
| every 16 | 1166 | 432 | 1028 | 309 | 212 | 213 | 5.573× | 5.374× |
| every 128 | 428 | 428 | 329 | 311 | 202 | 207 | 2.059× | 2.087× |
| phases | 7343 | 463 | 7241 | 341 | 321 | 280 | 26.507× | 26.405× |
| random | 1730 | 426 | 1641 | 303 | 216 | 222 | 7.772× | 7.713× |
| sum | 9650 | 568 | 9375 | 414 | 599 | 431 | 22.632× | 22.623× |
| sum miss | 9787 | 10134 | 9655 | 9519 | 10131 | 9888 | 0.98× | 0.999× |

The main gains on dense inputs come from avoiding promotion. On cancellations
the direct original is already as fast as auto. The scheduler saves most
relative to the direct guard when spills are sparse. At one in 128, the
first run took 207 ns versus 311 with early guards and 329 with no rewrite.
On dense sums the direct guard beat auto by about 3–4%. When sums miss
the domain, promotion remains necessary and checking adds work. Both runs'
per-CPU speedup ranges for that case include parity.

Each process pinned itself to four CPUs in sequence. After warmup, seven
rotations of a shuffled order put each policy in each position once per CPU.
Each measurement covers six passes over 512 rows using process CPU time.
Speedups are medians of CPU medians of paired ratios. Min and max describe
CPU variation, not confidence intervals. Timings exclude discovery and
binding. Neither cold-start benefits nor gains on independent applications
or stock CPython follow from these experiments.

[Run 1](adaptive1/results.csv) · [Paired times](adaptive1/adaptive-pairs.csv) ·
[Run 2](adaptive2/results.csv) · [Paired times](adaptive2/adaptive-pairs.csv)

## Reproduce

Follow the [prover build](NUMERIC_PROVER.md#verification-and-reproduction)
first, including the graph engine. From this directory run

```bash
DEST=clean bash build_adaptive.sh
"$W" verify_adaptive.py
here=$PWD
mkdir -p results
(cd results && "$W" "$here/bench_adaptive.py" >results.csv)
```

The [tests](verify_adaptive.py) passed 63,930 comparisons with the original
across six destinations, including malformed rows and phase changes.
ASan and UBSan passed on the experimental extensions with leak detection
off. The graph and numeric prover suites also passed.
