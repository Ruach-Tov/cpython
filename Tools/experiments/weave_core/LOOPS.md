# Loop recognition ensemble

[Fixture freeze](https://github.com/Ruach-Tov/cpython/commit/c55fee427ca4d03add80966b225f0c50af05b32c)
precedes the structural audit. These are deterministic synthetic kernels
written for the project. The splits reserve six shapes for evaluation.
The same author designed the fixtures and the audit, so independent
validation on external applications remains open. After this first audit
the holdouts are visible regression cases.

[Manifest](loop_manifest.json) pins the source, inputs and complete results.
[Oracle checks](freeze_loops.py) compare every emitted item using independent
equations, including a binomial sum for Fibonacci and prefix sums for PID.
Values are integer ticks with exact Fraction coefficients where needed.
The mortgage kernel returns monthly balances before any display-only
adjustment. These times exclude report formatting and interpreter startup.

| Kernel | Split | Median µs | Scalar audit |
|---|---|---:|---|
| Mortgage | Development | 1109.0 | Match |
| Savings | Development | 753.7 | Match |
| Moving average | Development | 1112.2 | Varying samples |
| Population | Holdout | 420.8 | Match |
| Cooling | Holdout | 1078.0 | Match |
| Portfolio | Holdout | 19037.5 | Nested accumulation |
| Fibonacci | Holdout | 34.5 | Coupled state |
| PID | Holdout | 54.1 | Multiple accumulators |
| Recurrent net | Holdout | 125.8 | Coupled state and ReLU |
| Bubble sort | Control | 366.9 | Data-dependent swaps |

[Baseline](loop_baseline.csv) on the 3.16 experimental interpreter, one
pinned CPU, ten rotating blocks of five calls after warmup. Wall times include
building result lists. No speedups or RL training are claimed.

[Offline audit](inspect_loops.py) reads unchanged fixture functions and
recognizes a counted loop that appends a rounded scalar state. It propagates
affine pairs through temporaries and lowers matches to Scan.states. All
1,312 recognized steps matched the oracles. This diagnostic assumes trusted
source, ordinary range and round builtins and the supplied exact arguments.
It never replaces live Python execution. Production use would also require
guards for bindings, observable behavior and resource limits.

Run from the Weave Core directory in the recurrence environment.

```bash
"$W" freeze_loops.py
"$W" bench_loops.py > local-baseline.csv
"$W" inspect_loops.py
```

## Follow-up on varying inputs

After the [initial audit](https://github.com/Ruach-Tov/cpython/commit/3afd1b0d6f54e6281298ec69fc449388d57b7d67),
we added a coefficient for the current sample. The audit now handles
5 of 9 kernels and 1,824 steps. The moving average was a known development
case. This is an offline source experiment under the same assumptions as
above. No ordinary Python function is replaced automatically.

The audit accepts a tuple of exact integers, carries a state coefficient,
sample coefficient and offset through the expression, and rejects nonlinear
cross-products. It clears the denominators once. At weight 1/8, both
x + w(s − x) and (1 − w)x + ws give the same four integers (7, 1, 0, 8).
The runner uses Python integers and rounds ties to even at each step.
A bound plan fixes the coefficients and checks new samples while consuming
them. A caller must rebind when constants change.

[Paired timings](input_scan.csv) on one pinned CPU, medians in microseconds.
The original uses Fraction and round. Inspection includes fetching source,
AST analysis, input checks, binding and execution in an already running
interpreter. Bound execution reuses the plan. All paths build the result
list. Each of six orders ran five times after warmup. Inputs shorter than
512 use prefixes and the largest repeats the same tuple eight times.

| Samples | Original | Inspect each call | Bound | Paired speedup incl. inspection | Paired speedup bound |
|---:|---:|---:|---:|---:|---:|
| 8 | 20.42 | 120.17 | 2.28 | 0.18× | 9.25× |
| 64 | 147.56 | 129.61 | 12.91 | 1.15× | 11.37× |
| 512 | 1214.74 | 255.86 | 95.28 | 4.83× | 12.95× |
| 4096 | 9745.81 | 1071.29 | 707.33 | 9.04× | 13.72× |

At 512 samples the middle half of paired ratios was 4.15–5.30× including
inspection and 12.36–13.87× bound. At 64 samples the inspection interval
crossed parity (0.92–1.27×). These are descriptive quartiles. No native
stream kernel, float equivalence or general application speedup is implied.
The [checks](check_input_scan.py) include 61,992 additional step comparisons.

```bash
"$W" freeze_loops.py
"$W" inspect_loops.py
"$W" check_input_scan.py
"$W" bench_input_scan.py > local-input-scan.csv
```
