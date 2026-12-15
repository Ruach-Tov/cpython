# Choosing among three exact execution strategies

[Holdout definitions](https://github.com/Ruach-Tov/cpython/commit/621bf1348202cee34d56ca646803ce2cf15c6b15) ·
[Policy frozen before timing holdouts](https://github.com/Ruach-Tov/cpython/commit/99a4bdc2c085388fbcd0277c889eb43fe53e0aa2)

The opt-in [selector](tier_plan.py) makes one decision per stable batch
of exact integer polynomial rows. It requires a GIL build with the
[fused evaluator](OPERANDS.md). Ordinary Python and the existing
[dynamic scheduler](COST.md) are unchanged.

```python
from egraph_cases import fixtures
from tier_plan import batch

_, source, domains, rows, _ = next(fixtures(False))
for n in (32, 8192, 262144):
    report = []
    answers = batch(source, domains, (rows * 512)[:n], report=report)
    print(n, report[0].tier, report[0].expression)
```

On this cubic, 32 rows use **direct** native execution, 8,192 use **fused**
input processing with the original arithmetic, and 262,144 use **rewrite**
with Horner's form. To inspect or reuse a bound callable, call
`fn, decision = choose(source, domains, rows)`. Reusing it keeps the
decision fixed. Every substituted row still passes a guard. Reconsider the
choice when the distribution changes.

## What triggers search

Unsupported expressions keep the original plan. Short batches under 96
rows and unsized inputs skip sampling. For eligible lists or tuples the
scheduler checks 8 rows, or 16 from 1,024 rows onward. It varies the offset
within each stratum. The native guard passes a validated snapshot to the
original prefix probe, which never calls an arbitrary-precision continuation.
Only sampled prefixes are repeated. No user-defined numeric conversion
runs ahead of the ordinary computation.

For W postfix words, estimated search cost is 15 µs times W squared.
Discount the first observed promotion and allow up to min(40, 2W) µs per
additional promotion. With at least two repeated field references, allow
6 ns per repeated reference on each accepted row. Scale these estimates
to the batch length. If estimated savings exceed cost, try bounded search
and independently prove the rewrite. Native-to-native changes additionally
require a shorter program. Otherwise prefer fused inputs for at least 384
rows with at least seven eighths of samples accepted and no sampled
promotions. Use direct execution elsewhere.

These are development-host heuristics. The forecast does not measure
elapsed time. The first [Python sampling pilot](tiers_pilot/dev.csv) spent
enough on validation to overwhelm small gains. The final selector reuses
native validation. Sampling can miss phases, and program length does not
capture all effects of shared computations.

## Fresh-batch findings

All figures include fresh compilation, decisions, optional search and
binding, and production of a result list. Ratios above one favor the
selector. Each range spans three process runs with different hash seeds.
The original direct baseline already bypasses Python plan dispatch.
These are synthetic kernels, not application or stock CPython speedups.

| Holdout | Rows | Choice | vs direct | vs prior scheduler |
|---|---:|---|---:|---:|
| Tiny calibration | 24 | direct | 0.75–0.87× | 1.06–1.15× |
| Calibration | 8,192 | fused | 1.07–1.28× | 1.30–1.42× |
| Numeric spelling drift | 8,192 | direct | 0.94–0.99× | 1.20–1.23× |
| Scaled residual | 1,024 | rewrite | 17.41–20.44× | 1.63–1.75× |
| First 40 rows expensive | 1,024 | direct | 0.97–1.01× | 1.14–1.20× |
| Last 424 rows expensive | 1,024 | rewrite | 8.54–9.02× | 2.10–2.15× |
| Rare promotions | 1,024 | direct | 0.94–1.01× | 1.20–1.27× |
| Bilinear interpolation | 16,384 | fused | 1.11–1.14× | 1.22–1.27× |

The residual has a large common weight and nearly cancelling inputs.
The search can add before multiplying. Sparse and early bursts each
produced only one sampled promotion, so the selector skipped search.
Eager search on the early burst was faster in all three runs. The short
batch pays for the decision object and dispatch even without sampling.
A [separate alternating trial](tier-short.csv) measured 17.52 µs direct
and 19.52 µs selected per 24 rows, 40 pairs of 100 fresh batches.

The development cubic illustrates a second tradeoff. At 512 rows the
selector lost to direct execution (0.84–0.90×). At 8,192 rows it measured
1.10–1.14×, and at 262,144 rows 1.14–1.15×. The largest batch repeats
the same 512 row objects. Search was not consistently faster than fusing
the original. Keep the fixed strategies available for known workloads.

[Holdouts 1](tier1/held.csv) · [2](tier2/held.csv) · [3](tier3/held.csv) ·
[Development 1](tier1/dev.csv) · [2](tier2/dev.csv) · [3](tier3/dev.csv)

Each summary has a paired CSV alongside it. The harness rotates five
strategies through each timing position on two pinned CPUs. Times are
medians of ten thread CPU measurements. Ratios vs direct and prior are
medians of paired ratios. The last column divides the lowest of the three
fixed median times by the selector median. Values above one can reflect
noise. The eager search control falls back if no candidate passes safety
checks. Input creation, imports and output comparison are outside timing.

## Checks and reproduction

The selector passed 24,576 cross-sink comparisons and 36,888 holdout
rows checked against separate integer oracles, plus signed-zero, exception
and misleading-sample checks. The same tests passed with both native
extensions built with ASan and UBSan, leak detection disabled.

After the [operand build](OPERANDS.md#reproduce), run from this directory.

```bash
"$W" check_tiers.py
"$W" check_tier_streams.py
"$W" tier_short.py
here=$PWD
for seed in 1 2 3; do
    mkdir -p "trial$seed"
    (cd "trial$seed" && export PYTHONHASHSEED=$seed &&
        "$W" "$here/bench_tiers.py" --held >held.csv &&
        "$W" "$here/bench_tiers.py" >dev.csv)
done
```
