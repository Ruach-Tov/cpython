# Recovering v4 JSON string performance by separating compilation units

[The v4 regression check](V4PERF.md) found a slowdown on pyperformance json_dumps HUGE against v3. The primary change here is a build experiment. [splitbuild.py](splitbuild.py) places v3's str implementation and method table in one compilation unit and v4's explicit UTF-8 and streaming sinks in another, linked into one extension with no LTO. The added methods have hidden C linkage visibility. Both are still available through the same Python module. The tagged code, public APIs and 16-bit instruction format are unchanged.

**Recommendation:** use split.so for subsequent experimental runs with this compiler. It recovers most of the measured HUGE loss. The file grew from 223,256 to 244,176 bytes (+9.4%). This prototype reuses the generated source prefix for static helpers. A permanent source organization could move shared helpers into headers and keep the sinks separate.

## Evidence

GCC 14.2 optimization remarks explicitly report the inline-unit-growth limit on calls from the string emitter to PyUnicode_WRITE. On this host the default at -O3 is 40. The inlining reports also show three extra np_visit expansions in v3 and none in v4. Freshly rebuilt control binaries with optimization reporting matched the two previously benchmarked binaries byte for byte.

[Generated-code summary](split-code.csv). Call counts are static sites in np_emit_leaf and np_emit together. The visit column counts GCC remarks matching Inlined np_visit/ and excludes the initial constant-propagated copy.

| Build | Visit expansions | nested_plan bytes | PyUnicode_WRITE calls | np_char calls | HUGE vs v4, paired |
|---|---:|---:|---:|---:|---:|
| V3 | 3 | 3759 | 0 | 0 | 1.35× |
| V4 | 0 | 1104 | 14 | 0 | 1.00× |
| Split | 3 | 3759 | 0 | 0 | 1.36× |
| Reversed object order | 3 | 3759 | 0 | 0 | 1.24× |
| Monolithic, growth limit 80 | 6 | 6237 | 0 | 0 | 1.25× |
| Monolithic, force PyUnicode_WRITE inline | 0 | 1104 | 0 | 15 | 0.98× |

[Compiler controls](splitcontrols.py) show that forcing only PyUnicode_WRITE moved the call boundary up to np_char. Raising the budget alone helped. Reversing the two objects moved nested_plan from 0x130c0 to 0x1adc0 and retained a gain. Split vs reverse was 1.024× [0.955, 1.106] on HUGE. These observations support a compiler inlining explanation. They cannot isolate a single causal call site or exclude layout effects.

## Timings

[Summary](split-summary.csv). Values above one favor split. Brackets give 95% bootstrap intervals.

| Test | Split vs tagged v4 | Split vs v3 |
|---|---:|---:|
| pyperf HUGE | 1.175 [1.012, 1.353] | 0.929 [0.788, 1.093] |
| pyperf aggregate | 1.187 [0.927, 1.478] | 1.064 [0.978, 1.771] |
| Paired HUGE | 1.360 [1.246, 1.557] | 0.969 [0.884, 1.011] |
| Paired aggregate | 1.174 [1.079, 1.270] | 1.045 [0.981, 1.121] |

The original HUGE regression reproduced in both comparisons. Neither design resolves a remaining gap to v3. Fresh-worker aggregate measurements are too noisy to establish a gain. Within process, NESTED improved 1.18× [1.08, 1.28]. EMPTY, SIMPLE, random floats and direct UTF-8 had no clear change vs v4. The blocking stream control to /dev/null gave 1.03× [1.01, 1.07]. No socket latency inference follows from that control.

[Fresh pyperf data](split-perf.csv) cover all six orders on each of two pinned CPUs. Each of 12 blocks uses one fresh worker per variant per case with two warmups and five measured values. Each value uses 12 loops for HUGE and three for the aggregate. [CPU 2](split2.csv) and [CPU 8](split8.csv) each supply 16 additional within-process blocks with shuffled cyclic rotations through every position. Supplemental cases use 4096 uniform floats or the mixed 1 MiB input of V4PERF.md. Input construction and output checks are outside timers. All raw values are ms. Statistics use median paired ratios of block medians with 5000 pooled block resamples, without corrections for multiple tests, time dependence or host differences. Intervals spanning one do not demonstrate equivalence.

## Reproduction

Use the [v4 scratch build](V4PERF.md) with generated realize.c, firstvec.c and firstvec.h, emit8.o, regpack.o, the previous compatibility extensions, pyperf 2.11.0 and the unmodified official script. This run used CPython 3.12.16 GIL, x86-64 AVX-512, shared AMD EPYC 9V74. Use permitted CPU IDs and adapt the input globs as needed.

    python3 splitbuild.py --controls
    python3 splitcontrols.py
    python3 splitinspect.py > split-code.csv
    python3 splitperf.py > split-perf.csv
    for cpu in 2 8; do
        python3 splitpaired.py "$cpu" 16 > "split$cpu.csv"
    done
    python3 splitstats.py split-perf.csv split?.csv > split-summary.csv
    PYTHONMALLOC=debug python3 splitcheck.py
    bash splitsan.sh

Both the debug allocator and ASan/UBSan passed 1276 decimal and string comparisons, 2890 direct UTF-8 and 46 fallback checks, 1300 stream comparisons, and 3296 surrogate placements plus mutation, interruption and error checks on split.so. The host and regpack.o remain uninstrumented, leak detection disabled. Other builds are diagnostic controls.
