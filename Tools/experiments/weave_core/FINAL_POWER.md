# When the consumer asks for one value

[Six frozen synthetic loops](https://github.com/Ruach-Tov/cpython/commit/bf9da4c7eb7301127f017d1a189414f2b1160c16)
return one affine projection of the final state. Their source and 54
reference results are pinned by SHA-256. Two more fixtures test rejection.
These are development measurements, with no claim of independent validation.

[compile_final](final_power.py) uses the existing symbolic assignment and
linear expression routines. It requires constant integer initialization,
one range(n) loop and a terminal affine return. It handles simultaneous
and sequential assignment and adds a homogeneous coordinate for offsets.
For displacement, velocity changes first, so the position row is (1,1,2).
The compiler declines list histories, callbacks, rounding, index-dependent
updates and nonlinear products. It assumes trusted unchanged source and
ordinary builtins. It does not implement automatic CPython dispatch,
observable tracing, resource limits or a general escape analysis.

The runner applies selected binary powers directly to the state and
squares the matrix between bits. No powers persist between calls. A 2 by 2
square shares the trace and off-diagonal product. At n = 131072 there
are 17 squares and one matrix-vector application. This counts arithmetic
operations. Python integer costs grow with operand width. Some matrices
can grow even when the requested projection stays small.

## Terminal result at 131072 steps

[Raw times](final_times.csv). Median paired original time divided by
candidate time, with interquartile ranges. Inspection includes source
retrieval, AST analysis, construction and execution in a running interpreter.
Bound calls reuse only the plan. Neither includes interpreter startup.

| Case | Including inspection | Bound |
|---|---:|---:|
| Fibonacci | 31.98 (30.69–32.96) | 35.13 (33.70–35.46) |
| Pell | 55.48 (53.42–57.15) | 58.06 (55.32–60.14) |
| Displacement | 24.91 (21.54–28.79) | 61.38 (57.71–64.65) |
| Rotation | 22.03 (20.07–25.57) | 430.29 (411.86–440.75) |
| Inventory | 30.36 (24.83–39.92) | 582.72 (566.96–584.41) |
| Tribonacci | 9.18 (9.13–9.92) | 9.46 (9.27–10.00) |

The original sweep used powers of two. A follow-up timed 4095 and 131071
with every binary digit set. At 131071 steps the inspected speedups in
table order were 24.87, 45.01, 21.16, 19.15, 19.26 and 13.57. Bound
inventory dropped to 113.93x. An all-ones count needs more matrix-vector
applications but saves the largest square relative to the next power of
two. These runs were separate and their timing differences also include
machine variation. Rotation and
inventory are simple loops with cheap closed forms, so these comparisons
measure the benefit over the submitted loops. At 512 steps every inspected
plan lost. Bound Fibonacci gained 3.16x but displacement managed 0.29x.
At 8 steps even bound Fibonacci managed only 0.10x. No automatic strategy
selection is enabled.

## Full histories

[Native measurements](prefix_times.csv) include input checks and output list
construction from existing plans. The C extension uses exact Python integers
and runs on one thread. It composes two-state affine maps in a balanced
tree, retaining left summaries to seed right subtrees. It allocates one
six-pointer map per step plus integer objects. The direct scan instead
keeps constant auxiliary state apart from integer widths and the output.

| Workload | Original µs | Direct C µs | Tree C µs | Original/direct | Original/tree |
|---|---:|---:|---:|---:|---:|
| Fibonacci 500 | 22.25 | 17.71 | 80.61 | 1.26 | 0.28 |
| PID 512 | 52.11 | 52.91 | 79.82 | 0.98 | 0.67 |

The [earlier Python tree](MATRIX_SCAN.md) took about 5 ms in separate
runs. The native tree is still more expensive than serial execution here.
No parallel speedup was measured.

## Reproduction

Experimental CPython 3.16, Linux x86-64, GCC, one pinned CPU. Run in this
directory with the same environment as the [matrix audit](MATRIX_SCAN.md).
The harness checks outputs, warms each mode, and runs all six orders twice
for terminal cases and five times for histories. Short calls use adaptive
batches. Divide batch nanoseconds by calls before taking paired ratios.

```bash
gcc -Wall -Werror -O3 -shared -fPIC -I../../.. -I../../../Include prefix.c -o _prefix.so
"$W" final_cases.py
"$W" check_matrix_scan.py
PYTHONMALLOC=debug "$W" check_final.py
"$W" bench_final.py > local-terminal.csv
"$W" bench_final.py --native > local-history.csv
```
