# Eight-lane binary64 decimal sizing

This experiment starts from the scalar C formatter at f876971. It requires GCC on a CPU with AVX-512F, DQ, CD and IFMA in addition to the existing encoder requirements. No runtime CPU dispatch. Tested with GIL CPython 3.12.16 compatibility extensions on a shared AMD EPYC 9V74 guest.

## Design

The plan remains one readable 16-bit RUN_FLOAT instruction per eligible array. The builder requests the aggregate length for preflighted homogeneous exact float sequences of at least 16 elements. Small arrays and tails retain scalar sizing. The existing emitter still spells each number with json_decimal. Nonfinite policy stays in preflight. Adjacent references to the same object at a batch start can share a scalar width.

[vectorwidth.c](vectorwidth.c) evaluates eight lower and upper rounding bounds at once. It gathers the existing scalar powers, multiplies in base 2^52 with IFMA, and accounts for carries, endpoint inclusion and asymmetric spacing. Each lane removes decimal places until its interval contains no multiple of ten. Width follows from the digit count and Python's fixed/scientific layout rules. Exact multiples of 1/256 below 10^7 in magnitude have a shorter path based on the reduced denominator. There is no per-element allocation or saved text.

## Measurements

[Balanced run](width42-summary.csv), 4,096 values. Speedup is scalar time divided by vector time. Width uses contiguous doubles and includes the ctypes crossing. Full dumps uses Python objects and includes planning, allocation and emission. The timed extension has only the SIMD change. Stock times are in the CSV. Width and dumps are distinct experiments and their ratios should not be multiplied.

| Input | Width speedup (95% interval) | Full dumps speedup (95% interval) |
|---|---:|---:|
| Uniform [0,100) | 2.375× [2.246, 2.426] | 1.260× [1.165, 1.289] |
| Arbitrary binary64 bits | 2.313× [2.259, 2.381] | 1.230× [1.126, 1.297] |
| Small scientific values | 2.090× [2.078, 2.154] | 1.211× [1.191, 1.228] |
| Whole floats | 6.427× [6.365, 7.029] | 1.519× [1.480, 1.627] |
| Eighths | 9.093× [8.908, 9.296] | 1.472× [1.438, 1.500] |
| Cents | 1.306× [1.301, 1.355] | 1.134× [1.069, 1.155] |
| Alternating random and eighths | 2.001× [1.980, 2.020] | 1.228× [1.174, 1.256] |
| Rows of 64 | — | 1.223× [1.177, 1.347] |
| 512 dicts with isolated floats | — | 0.995× [0.988, 0.997] |

Random dumps gained 1.049× at 16 and 1.276× at 512. The cutoff is provisional. Records have no eligible run and show a slight regression. In two noisier 25-block randomized runs with 65,536 values, random dumps gained 1.184× and 1.143× while 8,192 records measured 0.910× and 0.942×. Isolated random sizing varied from 2.324× to 5.007×. See [first](width7-summary.csv) and [second](width19-summary.csv) summaries. Repeat uses one shared float in the Python list, so its contiguous benchmark misses the identity optimization.

Balanced timings use 21 blocks of six short batches per implementation, shuffled across all orders. Reported ratios are medians of paired block ratios, each based on within-block median times. Intervals are percentile bootstrap estimates from 4,000 block resamples. The inputs are fixed. These intervals describe within-run variation only. The host exhibited substantial changes in effective speed across runs.

Median peak traced bytes across three separate dumps matched scalar for every measured input. Random at 4,096 used 78,893 bytes in both vs 85,713 stock. At 65,536 both used 1,257,669 vs 1,548,767 stock. The 512-record control used 23,397 vs 21,012 stock. Inputs were constructed before tracing. Tracemalloc excludes stack, static tables, code size and other untracked memory. The vector kernel uses bounded scratch space.

## Reproduction and checks

Use the scratch build from [EMPTY.md](EMPTY.md) including emptybuild.py and the earlier firstsweep.so. Select permitted CPUs.

    python3 widthbuild.py
    python3 widthcheck.py
    python3 numtest.py vecfloat bothfast
    bash widthsan.sh
    python3 widthbench8.py 7 > width7.csv
    taskset -c 8 python3 widthbench8.py 19 > width19.csv
    taskset -c 7 python3 widthbench8.py 42 --balanced > width42.csv
    for n in 7 19 42; do python3 widthstats8.py width$n.csv > width$n-summary.csv; done

All 1,045,983 lane widths matched CPython repr for finite numbers and json.dumps for special values. Tests cover all exponent fields, signed zeros, subnormals, powers of ten and neighbors, layout transitions, tails and one million random bit patterns. Both vecfloat and bothfast (including the root cache) passed 1,703 exact output comparisons each, including a million random patterns and 16,387 boundary values. Every timed payload was checked against stock.

ASan and UBSan checks passed on the vector kernel and combined extension, including the width and numeric suites, 3,458 nested comparisons and callback mutations, 299 empty/option comparisons with the existing subclass caveat in EMPTY.md, and 1,886 array comparisons with cycles. Leak detection was disabled. The host interpreter and existing regpack.o were uninstrumented. These tests do not exhaust binary64 or establish portability.
