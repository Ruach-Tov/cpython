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
