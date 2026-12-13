# Dirty 16-byte field profile

The original workload has 63,936 distinct exact strings. Each contributes 15 ordinary bytes and one newline after trimming. Input payload is 1,022,976 bytes and the quoted UTF-8 result is 1,086,914 bytes. The retained C build (keep) sizes 63,936 separate partial vectors. Staged v5 first assembles the slices, then classifies 15,984 full vectors. Even though staged allocates an intermediate, it amortizes JSON classification over four times as many characters per vector.

## Where time goes

Five processes pinned to separate logical CPUs, 11 randomized paired rounds of four calls per method, AMD EPYC 9V74, CPython 3.12.16, GCC 14.2. Each ratio or difference is paired within a round, then summarized by the median within each process and across processes. Ranges are the five process medians' extrema. Host variability is large. The uninstrumented end case measured 0.782× staged for keep (0.522–0.893) and 0.729× for compact (0.507–0.978). The original 0.553× estimate was from a different sweep. The direction reproduced in every process.

Separate instrumented builds time the native producer, sizing, allocation, replay and cleanup with thread CPU clocks. Staged sums the two calls' internal phases. Outer dispatch and intermediate destruction outside fusion_build are excluded from those phases. The numbers below are extra microseconds for keep relative to staged, from delta16.csv. The paired medians are independent and should not be added to reconstruct end-to-end timings.

| Newline position | Sizing difference | Emission difference |
|---|---:|---:|
| End | +319 (299–708) | +112 (75–301) |
| Start | +315 | +106 |
| Middle | +297 | +502 |
| Uniform random position | +324 | +940 |
| Two per field, positions 7 and 15 | +303 | +58 |
| End, tuple input | +320 | +5 |

For the original workload, the largest gap is sizing. Passing a tuple removes list snapshot work and still leaves this gap. A separate Linux SIGPROF profile of keep found 206/995 samples in batch_masks, 170/995 in scan_fields and 367/995 in emit_fields, plus 81/995 in a 1 KiB window around memcpy. Samples indicate where time is spent inside a build. They do not measure the difference between builds.

The tile probe uses fenced RDTSC every 17th tile of 64 fields. Subtracting the median adjacent timestamp overhead of 78 ticks from each interval, the median of three process medians for keep was 702 ticks preparing spans, 624 classifying and 156 mapping and appending records. Compact gave 572, 650 and 312 ticks respectively. These are approximate typical-tile TSC ticks, not core cycles. Sparse reallocations can be missed. Address preparation and classification both merit attention. The 16-byte record alone cannot explain the full cost.

Several sampled instruction addresses were adjacent to type checks. Compiling the extension translation units with -DNDEBUG, leaving the same prebuilt v5 objects, yielded 0.548× staged for keep (0.469–0.731). The regression survives disabling those checks. This comparison is limited to that compiler flag.

## Why position matters

The singleton path copies the prefix, emits the escape and copies the suffix. Moving the newline to the middle turns one short copy into two. Random positions vary both lengths. Two short escapes already enter send32. The isolated single probe sends a 16-byte field containing one short escape through the same operation. No cross-field vectorization was used.

| Position | Speedup vs keep (range) | vs staged |
|---|---:|---:|
| End | 1.11 (0.87–1.81) | 0.76 |
| Start | 1.18 (1.08–1.31) | 0.91 |
| Middle | 1.40 (1.15–1.53) | 0.78 |
| Random | 1.72 (1.38–2.02) | 0.69 |

The end-position change is inconclusive. The stronger middle and random results support a cost from variable-length copies. No hardware branch-miss or cache-miss counters were used. This probe passed the batch, classifier, nested, native and common debug allocator tests and each timed implementation was checked against CPython. Default code is unchanged.

For the original case, investigate a sizing loop that reads each exact short string directly and emits its final key without staging spans or remapping keys. For variable escape positions, retain the single-field operation as a separate comparison.

## Reproduce

Follow [BATCH.md](BATCH.md) through building keep and compact, with pre_class, ascii_sample.so and the absolute V5 path. Use a scratch copy and adjust CPU IDs as appropriate. Phase and tile probes are single-thread diagnostics for successful calls only.

    python3 build_dirty16.py "$V5"
    python3 release_dirty16.py "$V5"
    python3 single_dirty16.py "$V5"
    python3 tiles_dirty16.py "$V5"
    (cd dirty_single && PYTHONPATH=.. PYTHONMALLOC=debug python3 -X dev -c 'import _common;import test_batch,test_classes,test_transform,test_native,test_common')
    export MALLOC_MMAP_THRESHOLD_=16777216 MALLOC_TRIM_THRESHOLD_=-1
    for m in keep compact stage; do
        d=batch_$m
        if [ "$m" = stage ]; then d=pre_class; fi
        PYTHONPATH=$d taskset -c 3 python3 -P sample_dirty16.py "$m" >dirty16_$m.csv
    done
    for i in 1 2 3 4 5; do
        taskset -c "$i" python3 bench_dirty16.py "$i" clock >phase16_$i.csv
        taskset -c "$i" python3 bench_dirty16.py "$i" plain >plain16_$i.csv
        taskset -c "$i" python3 bench_dirty16.py "$i" single >single16_$i.csv
    done
    for i in 1 2 3; do taskset -c "$i" python3 measure_tiles.py >tile16_$i.csv; done
    for p in phase16 plain16 single16; do python3 summarize_dirty16.py "$p"_?.csv >"${p}_summary.csv"; done
    python3 delta_dirty16.py phase16_?.csv >delta16.csv
