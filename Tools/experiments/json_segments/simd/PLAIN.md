# JSON performance with ordinary code placement

Benchmark bothfast.so from [VECTORWIDTH.md](VECTORWIDTH.md), built with the usual GCC -O3 setup. It combines the empty-root cache, recursive plan and SIMD float sizing. No experimental placement, padding or alignment flags. On this build np_visit, np_emit_leaf and np_emit were at 0xcc90, 0xcfc0 and 0xdf20. This is a GIL CPython 3.12.16 compatibility-extension experiment on a shared AMD EPYC 9V74 guest. Stock is the installed _json and new312 is the fork baseline from [MACRO.md](MACRO.md).

Follow those build instructions including official_dumps.py and pyperf 2.11.0 in scratch. Use permitted CPU IDs. All paths verify output against stock outside the timers.

    python3 plainperf.py > plainperf.csv
    for c in 2 8; do
        taskset -c $c python3 plainpaired.py > plain$c.csv
    done
    python3 plainstats.py plain2.csv plain8.csv > plainresults.txt

The pyperf aggregate runs the original pyperformance json_dumps benchmark with all four cases. Twelve randomized blocks cover each order twice. Each encoder gets one fresh worker per block on CPU 2, two warmups and five measured values, four loops per value. The raw means and standard deviations in ms were 13.879 ± 6.827 stock, 12.085 ± 3.623 fork and 8.972 ± 3.418 combined. The median paired speedup based on worker medians was 1.483× [1.131, 2.071] vs stock and 1.536× [1.101, 1.747] vs fork. The host was noisy.

For corroboration run the same official function and data inside one process per CPU. Each block uses all six orders in shuffled sequence. Median time per encoder within each block gives paired ratios. ALL is a direct aggregate measurement. EMPTY serializes 2,000 empty dicts, SIMPLE and NESTED each serialize 1,000 dicts, and HUGE serializes one list of 1,000 references to the nested dict. The two supplemental float lists contain 4,096 uniform [0,100) or sequential i/8 values. Both are outside the official benchmark, which has no floats.

[Results](plainresults.txt) give block counts and median ms for stock, fork, combined, then median paired speedups stock/combined and fork/combined. Intervals resample blocks 5,000 times and take percentile bounds. Ratios of separate marginal medians need not equal median paired ratios. These intervals reflect this run and do not account for systematic variation across hosts. No interpreter-wide inference follows.

| Paired wall time | Speedup vs stock (95% interval) | Speedup vs fork (95% interval) |
|---|---:|---:|
| ALL | 1.364× [1.275, 1.419] | 1.428× [1.359, 1.500] |
| EMPTY | 1.090× [0.988, 1.195] | 1.163× [1.042, 1.269] |
| SIMPLE | 1.242× [1.122, 1.278] | 1.347× [1.262, 1.404] |
| NESTED | 1.483× [1.377, 1.612] | 1.729× [1.655, 1.887] |
| HUGE | 2.358× [2.080, 2.914] | 2.655× [2.280, 2.866] |
| Supplemental random floats | 9.625× [7.873, 11.859] | 9.316× [8.587, 10.283] |
| Supplemental eighths | 7.265× [7.009, 7.861] | 7.271× [7.018, 7.994] |

The two CPU-specific aggregate estimates against stock were 1.299× and 1.389×. EMPTY is inconclusive against stock. Float comparisons include the entire encoder change since baseline. See VECTORWIDTH.md for the incremental benefit of SIMD sizing.
