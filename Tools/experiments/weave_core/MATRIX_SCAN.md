# Coupled recurrences and exact prefix composition

Run from Tools/experiments/weave_core with the same interpreter and imports
as [the original loop audit](LOOPS.md).

```bash
"$W" freeze_loops.py
"$W" check_input_scan.py
"$W" check_matrix_scan.py
"$W" bench_matrix_scan.py > local-matrix.csv
```

[recognize](matrix_scan.py) returns a reusable callable, its input and an
optional matrix plan. This offline experiment assumes trusted top-level
fixture source, ordinary builtins and unchanged bindings. It does not
intercept calls or prove arbitrary Python safe to replace. The generated
loop uses only internal variable names and bound exact integers. It
checks each new input. A declined plan leaves the original code available.

The five scalar scans and two coupled loops match 2,836 outputs across
seven of nine numerical fixtures. Fibonacci and PID are now development
cases. The portfolio and sort control decline. The new recognizer skips
the network in this evaluation. The original freeze still checks its oracle.

## Recovering the matrix

Symbolic execution tracks a row per name. Tuple assignments evaluate all
right sides before replacing rows. Sequential statements immediately see
the updated rows. The final row computes the observed output from the
old state, current input and constant. There is no feedback from output.

| Loop | Columns | Next state rows | Output row |
|---|---|---|---|
| Fibonacci | a, b, unused, 1 | (0,1,0,0), (1,1,0,0) | (0,1,0,0) |
| PID | area, last, error, 1 | (1,0,1,0), (0,0,1,0) | (2,-3,13,0) |

For PID the coefficient 13 is the sum of the three gains. The integral
already includes the current error and the derivative uses the old error.
The serial tree experiment substitutes each sample into the translation
column. Pairing successive homogeneous matrices in time order (second
times first) gives a balanced reduction. The downward pass recovers each
incoming state, so every output remains observable.

## Rounding is a proof obligation

For round((a*x + u*s + b)/d), require integer slopes a/d and u/d.
Translation by an integer preserves nearest rounding away from ties.
At a half tie require both slopes even, so translation preserves parity
too. Then the offset can be rounded once. This sufficient condition can
decline safe cases. All five frozen scalar loops retain per-step rounding.
For weight 1/2, start 0 and samples (1,1), the correct history is [0,0].
Rounding only the final exact value 3/4 instead gives 1.

## Measurements

[Raw nanoseconds](matrix_scan.csv) on one pinned CPU, experimental CPython
3.16, full result lists, one warmup and two timed rounds of all 24 orders.
Medians in microseconds. Inspection includes compilation and execution.
The tree is a serial Python correctness experiment with materialized
matrices. No parallel hardware speedup was measured.

| Case | Original | Inspect each call | Bound | Tree | Paired original/bound median (IQR) |
|---|---:|---:|---:|---:|---:|
| Fibonacci 500 | 24.86 | 353.42 | 25.35 | 5362.85 | 0.98 (0.93–1.06) |
| PID 512 | 55.53 | 458.23 | 63.11 | 5199.72 | 0.88 (0.84–0.91) |

An earlier [two-pass run](matrix_two_pass.csv) checked input types in a
separate traversal and measured 71.75 µs bound PID. The final loop checks
types inline. Separate runs can differ in noise. Keep original execution
for these workloads pending a cheaper backend. The Fibonacci fixture
requires every value, so final-state exponentiation would lose outputs.
