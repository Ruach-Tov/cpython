# Bounded equality saturation for exact Weave plans

[Freeze the fixtures](https://github.com/Ruach-Tov/cpython/commit/71d073754d7676a69805286c98fc05eb41c64cc9) ·
[Freeze the search before holdout timing](https://github.com/Ruach-Tov/cpython/commit/83799893598355200502aef3cc54fe6675f819ea)

## What changed

[Search](bounded_egraph.py) builds on the earlier equality_lab union-find
and congruence closure. It adds associativity to commutation, distribution
and factoring, retains a partially explored graph on budget exhaustion and
extracts up to four terms per class. Native coefficient safety ranks first,
then word count and lexical order. This heuristic can miss a good form.
It does not model sharing costs or guarantee a global minimum.

The bounds are 512 allocated nodes, eight rounds and 12,000 inner match
checks, in addition to the prover limits of 31 postfix words and 256
expanded monomials. Children have smaller total degree summed over monomial
occurrences, so this grammar has acyclic dependencies. The grammar treats
every input as a variable, even a field constrained to −1 for subtraction.

E-classes encode formal polynomial equality. Before execution, the separate
[numeric prover](NUMERIC_PROVER.md) reconstructs the polynomial, checks zero
signs and coefficient bounds, and only selects a safe native candidate if
the original lacks a native guarantee. The adaptive guard validates the row.
Use this offline, on a GIL build with exact integer domains.

```python
from bounded_egraph import search
report = search(source, domains, skip_native=True)
run = report.plan.bind(burst="auto") if report.selected else report.plan
print(report.reason, report.selected)
result = run(row)
```

## What the search discovered

The cubic yielded Horner's form without a special rule. The original
already fit, so the execution policy kept it. For the scaled Gaussian row,
search transformed p·b − a·c + p·d − a·e into (b+d)·p − (c+e)·a.
The large pivot now multiplies a small sum. The bounds suffice without
assuming a particular relation between the two operands.

[Fixtures](egraph_cases.py) contain 512 deterministic rows per kernel.
The last three families were reserved for evaluation. Independent Fraction
formulas and exact text comparisons against the original engine produced
[frozen digests](egraph-baseline.txt). These are authored mathematical kernels,
including one expansion generated with SymPy 1.14.0. They do not measure
whole applications. The three large-coefficient cases deliberately stress
promotion and all 512 original rows promote in each. The other five never
promote. The released prover selected no alternative on these eight cases.

| Kernel | Allocated nodes | New plan | Warm vs original, runs 1 / 2 | Fresh 512 rows vs original |
|---|---:|---|---:|---:|
| Cubic | 134 | No | 1.03 / 1.00× | 0.051× |
| Scaled Taylor cubic | 110 | No | 1.00 / 0.96× | 0.058× |
| Determinant | 26 | Yes | 44.14 / 46.99× | 8.73× |
| Two mortgage updates | 202 | No | 1.03 / 0.95× | 0.055× |
| Quadratic Bézier | 102 | No | 0.98 / 0.99× | 0.083× |
| Gaussian row | 117 | Yes | 67.68 / 65.44× | 3.85× |
| Regression numerator | 512 | No | 1.07 / 1.01× | 0.019× |
| SymPy expansion | 86 | Yes | 72.62 / 75.47× | 4.98× |

The regression numerator reached the node cap. All other searches reached
a fixed point. Warm results on unchanged plans reflect timing variation.
Selected results include direct native dispatch and adaptive scheduling.
Baseline is the original exact Weave graph, not stock CPython.

[Development](dev-egraph.csv) · [Held out](held-egraph.csv) ·
[Development repeat](egraph_repeat/dev-egraph.csv) · [Holdout repeat](egraph_repeat/held-egraph.csv)

The [warm harness](bench_egraph.py) rotates all six orders of three plans
on each of four pinned CPUs, measuring process time over six passes per trial.
Ratios are medians of per-CPU paired medians. CPU ranges are descriptive.
Each summary has an adjacent -pairs file. Search times are separate medians
of nine calls. The [batch harness](egraph_batch.py) includes fresh compilation,
binding and output lists in each of six orders on one CPU, excluding imports
and fixture preparation. The three wins all lost to plain graph compilation
at 32 rows. At 128 rows the Gaussian result was close to parity.

## Follow-up after seeing the holdouts

[Batch costs](egraph-batch.csv) motivated a separate [early exit trial](egraph-preflight.csv).
The optional skip_native flag stops before saturation if analysis already
proves the source native. This preserves all eight choices by construction
under the current selection policy. For 512 regression rows the whole batch
fell from 19.74 ms to 0.52 ms in separate runs, still above 0.37 ms for
the plain graph in the second run. Across the five unchanged kernels,
the early exit yielded 0.73–0.83× versus plain compilation at 512 rows.
The check itself costs time. This follow-up is exploratory and needs new
holdouts. A future cost model that can replace native plans must reconsider
this shortcut.

## Reproduction

Follow the [adaptive build](ADAPTIVE.md#reproduce). Run in this directory
in a disposable checkout since benchmark scripts write paired CSV files.

```bash
"$W" egraph_cases.py | diff - egraph-baseline.txt
"$W" check_egraph.py
"$W" bench_egraph.py
"$W" bench_egraph.py --held
"$W" egraph_batch.py
"$W" egraph_batch.py --skip-native
```
