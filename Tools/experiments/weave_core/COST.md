# When should Weave pay for equality saturation?

The [bounded search](EGRAPH.md) can eliminate promotion to arbitrary precision.
It also costs milliseconds to compile. This opt-in scheduler estimates whether
enough work remains in a batch to recover that cost. It leaves extraction
ranking unchanged. It does not optimize ordinary Python float operations.

```python
from cost_plan import batch, Domain

notes = []
source = 'float(a)*float(c)+float(m)*float(a)*float(b)'
domains = dict(a=Domain(10**16+1,10**16+1), m=Domain(-1,-1),
               b=Domain(9991,10400), c=Domain(9991,10400))
rows = [dict(a=str(10**16+1),m='-1',b='9991',c='9992') for _ in range(512)]
answers = batch(source, domains, rows, report=notes)
assert answers == ['10000000000000001.0'] * 512
print(notes[0])
```

Use stable lists or tuples of ordinary string dictionaries on a GIL build.
Batches smaller than 64, iterators and unsupported expressions take the
ordinary exact path. No decisions or input rows are cached across calls.
Timing affects the schedule. A new plan must still pass the numeric prover
and each substituted row must pass its guard.

## Scheduling rule

1. Run the original directly. At promotion the native observer counts
   in-domain events and misses and resumes from the live stack. It never
   re-executes completed rows. Observe windows of eight rows, doubling on
   quiet windows up to 64.
2. Measure thread CPU time per window. Subtract 700 ns per row, discount
   excess time by the eligible fraction of promotions, and cap the estimate
   at 50 µs per eligible event. Multiply the lower of two successive per-row
   estimates by the remaining length. Require more than 20 µs times the
   square of the original postfix length. These are host-specific heuristic
   constants, not limits or guarantees.
3. Require at least one sixth of that estimated search cost in recent
   eligible work. A window without eligible events clears this credit.
   When at least 64 rows remain, probe 16 regularly spaced future rows.
   Only exact dictionaries with exact string keys and eligible values can
   enter the native prefix probe. It performs no Python continuation.
   Discount the forecast by the fraction of sampled promotions after
   reserving one hit as a margin. A veto delays sampling again by at least
   64 rows or a quarter of the remaining batch, whichever is larger.
4. Search at most once. Bind the proved candidate with adaptive execution
   for the remaining suffix, or continue with the original. The report
   gives the pre-sampling forecast, actual search and binding time,
   observation counts and selected expression.

## The held-out failure and the follow-up

We froze the [streams](https://github.com/Ruach-Tov/cpython/commit/656cf4a070b752cf68af3087d5bde0c933892b1b)
and [initial scheduler](https://github.com/Ruach-Tov/cpython/commit/478ef03eb9587dee3bc10682846833f3e1834b13)
before timing them. The first policy used steps 1–2 with a maximum window
of 256, then searched directly. A costly 16-row prefix fooled it into
spending several milliseconds on the cheap suffix. Speedups were 0.238×
and 0.187×. Requiring more evidence alone moved the problem to longer
prefixes. The later sampling policy below was developed on these results.
It needs independent validation. Periodic inputs can fool fixed samples.

| 2,048 rows | Initial vs plain | Final vs plain | Final vs eager |
|---|---:|---:|---:|
| Balance four scaled items | 9.14 / 8.72× | 8.77 / 8.72× | 0.87 / 0.87× |
| Expensive second half | 2.12 / 2.31× | 3.73 / 3.63× | 0.64 / 0.71× |
| Expensive first 16 | 0.24 / 0.19× | 1.09 / 1.11× | 4.76 / 4.60× |
| Sparse promotions | 0.95 / 0.95× | 0.97 / 0.97× | 2.04 / 1.94× |
| Domain misses | 1.01 / 1.05× | 1.05 / 1.01× | 1.10 / 1.06× |
| Irreducible result | 1.01 / 0.97× | 0.99 / 0.95× | 0.97 / 0.99× |

For the separate prefix sweep, final search stayed off through 128 costly
rows, ran once in 12 trials at 256, and always ran at 512 and above.
Known dense inputs still favor eager search. At 512 rows the final policy
gave 5.55–5.98× on the determinant, 3.08–3.11× on the Gaussian row and
3.82–3.86× on the SymPy expansion versus plain Weave. At 128 rows it
missed profitable searches and slowed down several native kernels.
Direct original execution alone was often fastest on native batches.

## Why Horner stayed off

In a [separate trial](native-cost-trial.csv), direct evaluation took 285 ns
for the original cubic and 255 ns for Horner. Guarded Horner took 400 ns.
The other three native candidates also lost with full guards. A useful
next experiment is to combine guard checks with parsing.

## Measurement and reproduction

These synthetic kernels compare exact Weave plans. Plain compiles the
original graph, direct additionally bypasses Python dispatch, eager calls
search with skip_native enabled and dynamic includes observation, search
and execution. Each trial constructs a fresh plan and output list. Inputs
and imports are outside the timer. Two pinned CPUs each run four rotations.
Ratios are medians of eight paired thread-time ratios per run. The two
runs show variation, not confidence intervals. The burst sweep uses six
alternating trials on one CPU. Timing summaries have adjacent paired CSVs.

[Initial streams](stream-cost.csv) · [Repeat](cost_repeat/stream-cost.csv) ·
[Credit alone](cautious/bursts.csv) · [Final streams](final_cost/stream-cost.csv) ·
[Repeat](final_repeat/stream-cost.csv) · [Kernels](final_cost/kernel-cost.csv) ·
[Repeat](final_repeat/kernel-cost.csv) · [Prefixes](final_cost/bursts.csv) ·
[Repeat](final_repeat/bursts.csv)

Follow the [adaptive build](ADAPTIVE.md#reproduce) and rebuild the extension
for the new observer. Use a fresh result directory.

```bash
DEST=clean bash build_adaptive.sh
"$W" check_cost.py
"$W" verify_adaptive.py
here=$PWD
mkdir -p cost_results
cd cost_results
"$W" "$here/bench_cost.py" >kernel-cost.csv
"$W" "$here/bench_cost.py" --streams >stream-cost.csv
"$W" "$here/cost_bursts.py" >bursts.csv
```

Use --initial or --cautious with bench_cost.py to disable both refinements
or sampling alone. Tests covered 23,040 batch result comparisons across
six destinations, malformed rows, exception ordering, deterministic clock
controls and sample vetoes. The rebuilt observer passed these checks and
63,930 adaptive comparisons under ASan and UBSan with leak detection off.
