# SIMD decimal realization for JSON float runs

[emit8.c](emit8.c) adds eight-lane emission to the [vector sizing experiment](VECTORWIDTH.md). The baseline is bothfast.so with SIMD sizing and scalar emission. The candidate realize.so changes emission for RUN_FLOAT sequences with at least 16 exact floats and one-byte Unicode output. The plan still uses one 16-bit instruction for the entire run. No per-element metadata, runtime code placement or heap scratch was added.

## Algorithm

1. Extract binary64 fields in eight lanes. Short dyadic fractions use a power of five and shift to form an exact coefficient. Other finite nonzero values use the same table and IFMA multiplication as sizing to calculate the rounding interval and its center.
2. Coarsen each lane independently. Keep the truncated center and a sticky bit for discarded nonzero bits or digits. Round just once at the final precision, breaking exact ties toward even and clamping to the admissible interval. On the second iteration try a twelve-digit jump when the coarser interval still contains an integer. Other lanes wait during a successful jump.
3. Split the coefficient into a leading digit and two groups of eight. Vector arithmetic divides the groups into four-digit, two-digit and one-digit pieces, then adds ASCII zeros. Short fixed spellings need only one group. Use masked stores for exact boundaries.
4. Each lane places its sign, point, exponent and separators at the variable output position. The final partial batch, nonfinite spelling and wider Unicode outputs use scalar paths. Repeated identical objects at a batch start reuse their first spelling. The latter speedup is a separate loop optimization.

## Measurements

Shared AMD EPYC 9V74 guest, GIL CPython 3.12.16 compatibility extensions, GCC -O3. [Block summaries](emission-summary.csv) compare against the previous scalar emitter. Bigger is faster. At 4,096 values the following ratios measure different scopes and must not be multiplied.

| Input | Isolated emission | Complete dumps (95% interval) |
|---|---:|---:|
| Uniform [0,100) | 1.472× | 1.404× [1.359, 1.456] |
| Arbitrary binary64 patterns | 1.589× | 1.397× [1.338, 1.553] |
| Small scientific | 1.452× | 1.386× [1.305, 1.461] |
| Cents | 1.765× | 1.376× [1.318, 1.422] |
| Eighths | 2.178× | 1.893× [1.816, 1.919] |
| Whole floats | 1.151× | 1.237× [1.215, 1.261] |
| Alternating random and eighths | 1.125× | 1.141× [1.112, 1.165] |
| Repeated reference to pi | 2.383× | 1.716× [1.629, 1.786] |
| Nested rows of 64 | — | 1.305× [1.241, 1.350] |

Random lists of 16 and 65,536 gained 1.054× and 1.369× respectively. The ineligible control (512 dicts each holding one float) measured 1.005× [0.951, 1.031]. All traced peaks matched the prior implementation, including 78,893 and 1,257,669 bytes for 4,096 and 65,536 uniform values. Tracemalloc excludes stack, static storage and code size. This experiment measures latency and traced heap usage. It does not measure energy.

Isolated tests use prebuilt PyObject pointer arrays, preallocated output with guard bytes, a ctypes crossing with the GIL held and a scalar control calling json_decimal. Each CPU has 31 blocks of eight shuffled balanced batches. For dumps use 21 blocks per CPU, six orders per block, matched call counts and three separate peak measurements per case. The shared host had substantial timing variation, especially for stock, which can take much longer per batch. [Matched-duration results](matched-summary.csv) independently target 3 ms batches with at least one call, 13 blocks per CPU. Both use median within-block times then median paired ratios. Intervals resample blocks 4,000 times. Estimates are conditional on these builds and CPUs, with no correction for placement variation.

## Reproduce

Follow VECTORWIDTH.md through widthbuild.py. Requires the previous x86-64 AVX-512 setup including IFMA, DQ and CD plus BW and VL. No runtime CPU dispatch. In a scratch build with the previous test dependencies, adjust CPU IDs if needed.

    python3 emitbuild.py
    PYTHONMALLOC=debug python3 emitcheck.py
    python3 numtest.py realize
    bash emitsan.sh
    for c in 2 8; do
        taskset -c $c python3 emitisolated.py > isolated$c.csv
        taskset -c $c python3 emitbench.py realize 21 > emission$c.csv
    done
    for c in 8 2; do
        taskset -c $c python3 emitmatched.py > matched$c.csv
    done
    python3 emitstats.py emission?.csv isolated?.csv > emission-summary.csv
    python3 emitstats.py matched?.csv > matched-summary.csv

The numeric suite matched CPython on 1,703 comparisons including 1,000,000 random bit patterns and 16,387 boundary values. A further 1,276 checks include nextafter neighbors, custom separators, object reuse, signed zeros, special values and Unicode fallbacks. ASan and UBSan passed these suites and 3,458 nested, 299 empty/option and 1,886 array comparisons, including cycles and callback mutations. See EMPTY.md for the existing dict subclass differences. Sanitizers cover the extension and new kernel, with leak detection off and the interpreter and regpack.o uninstrumented. Differential testing is not exhaustive proof for binary64.
