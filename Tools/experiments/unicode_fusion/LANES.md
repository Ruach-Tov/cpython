# Carrying SIMD groups across sizing and replay

The private builds at 4e059bc address the [dirty-16 regression](DIRTY16.md). The default extension stays unchanged. This is a Linux x86-64 AVX-512 experiment on GIL CPython 3.12.16, GCC 14.2, AMD EPYC 9V74. It measures slicing and quoting as one JSON string with UTF-8 bytes output. It does not measure general json.dumps performance.

## Result on the original workload

63,936 distinct bracketed ASCII strings each contribute 15 ordinary bytes and a newline. Before grouping, each payload used 16 lanes of a 64-byte classifier. Four exact 16-byte loads plus register inserts now form one vector. This reduces 63,936 classifications to 15,984. The two-field variant uses two 32-byte loads. No source fields need to be adjacent.

In a focused repeat on dirty 16, all seven process medians favored grouping. Each process pinned to its own logical CPU ran 31 paired rounds, randomly choosing ABBA or BAAB order with three calls in each position. Other sanitizer work ran on the host during the repeat. The earlier main sweep ran separately.

| Comparison (reference time / candidate time) | Median | Process range |
|---|---:|---:|
| Staged v5 / grouped | 1.806 | 1.640–1.853 |
| Previous direct tile / grouped | 2.842 | 2.607–3.021 |
| Staged v5 / adaptive | 1.842 | 1.751–1.969 |

In lane_pair_summary.csv the corresponding rows are stage, direct and adaptive. The last row compares adaptive with staged v5 independently. It cannot establish a speed difference between adaptive and grouped.

## What changed

- **direct** uses [single-pass per-field sizing](TILE.md) and full dirty records. **stage** uses the d40e4bc extension for s followed by j with a complete str intermediate.
- **split** classifies across fields, then separates the result into the original per-field records. This control pays for splitting and retains the original emitter.
- **group** keeps a single escape mask per dirty group, keyed by its first field. Replay loads the same group again and emits two 32-byte halves with send32. Clean groups use a masked store. Hex groups use the existing escape writer with a local 64-byte array. No full intermediate string is needed.
- **compact** uses the grouped algorithm with the existing compact tape. **oldcompact** is the per-field compact baseline.
- **adaptive** keeps the full grouped format, with a zero-mask marker before a heterogeneous 64-field tile. A zero mask is otherwise never recorded. That tile uses the previous per-field sizing and replay. The marker is checked before any fixed-width load. Regular tiles on either side remain grouped.

Eligibility requires an existing eligible slice batch, one JSON layer, at least 16 fields, a 16- or 32-byte first payload and exact compact ASCII for grouped reads. A repeated initial triple stays on the old identity path. Widths exclude the trimmed characters. The owned tuple preserves source lifetimes. The last partial group pads inactive bytes with ordinary ASCII and writes only the measured length. Wider str output uses generic replay. Failed trials, unsupported inputs and mask capacity limits retain fallback. There is one additional private 16-bit opcode, with no changes to public str or the extension ABI.

## Initial sweep

Five pinned processes, 11 shuffled rounds each. Three calls per timed method for 30,000 fields or more and five otherwise. Most payloads are approximately 1 MiB. CPU ratios are paired within a round, then summarized by the median within each process and across processes. Absolute times in the CSV are independently summarized. Ranges are descriptive extrema, not confidence intervals. Host variability is high, so prefer the balanced repeat for dirty 16.

| Case | Group vs direct | Group vs staged v5 |
|---|---:|---:|
| Clean 16 | 1.90 | 2.29 |
| Final newline 16 | 2.90 | 2.15 |
| Random newline position 16 | 4.67 | 2.04 |
| Two newlines 16 | 2.27 | 1.67 |
| Alternating newlines 16 | 2.47 | 1.98 |
| NUL 16 | 1.98 | 1.48 |
| Sparse newline 16 | 1.99 | 2.33 |
| Clean 32 | 1.60 | 2.23 |
| Final newline 32 | 1.89 | 1.85 |
| Random newline position 32 | 3.19 | 1.61 |
| NUL 32 | 1.48 | 1.49 |
| Sparse newline 32 | 1.71 | 1.96 |

The 12 uniform workloads had median ratios of 1.99 vs direct and 1.97 vs staged. NUL 32 was the only uniform case whose range included one in both comparisons. The 64-byte control bypasses grouping. The mixed and late-width controls are also excluded from those medians.

In a separate instrumented run on dirty 16, split sped up sizing 1.45× vs direct. Keeping groups intact gave 3.02× sizing and 4.11× emission vs direct. Grouped emission for random positions reached 11.32× (10.31–12.47). In uninstrumented dirty 16, split alone was inconclusive at 1.12× (0.64–1.51), but group beat split 2.44× (2.16–4.42). The comparison includes fewer tape entries and fixed-width access as well as SIMD utilization.

## Limits and memory

A single short field appended to otherwise uniform dirty-16 input defeated the initial trial. The follow-up adaptive version reached 1.92× staged (1.81–2.14) and 2.89× the initial grouped build on that input. Replacing one field near the middle and roughly every 1,024th field yielded 1.54× staged. Cycling 16, 32, 48 and 64 bytes throughout every tile left adaptive at 0.92× staged (0.86–1.04). This variant handles occasional exceptions best. An ineligible non-ASCII or over-limit field can still discard the whole trial.

| Peak traced heap bytes | Direct | Group | Old compact | Group compact | Staged |
|---|---:|---:|---:|---:|---:|
| Dirty 16 | 2,647,067 | 1,860,635 | 1,860,635 | 1,860,635 | 2,143,940 |
| Dirty 32 | 1,835,067 | 1,572,923 | 1,441,851 | 1,572,923 | 2,111,972 |

tracemalloc includes the snapshot and output, excluding input construction, native stack and untracked allocation. The full tape needs a quarter as many records for dirty 16. Grouped compact can use more memory than per-field compact on dirty 32 because two singletons become a multi-escape record. The adaptive marker also consumes a record for every heterogeneous tile.

## Reproduce

Use the scratch setup from TILE.md including the direct batch and clock builds, pre_class, clock_stage and ABI readers. Set V5 to the absolute path of the v5 scratch build. Adjust taskset IDs for the host.

    python3 build_lanes.py "$V5" split group compact clock_split clock_group adaptive
    bash check_lanes.sh
    SANITIZE=1 bash check_lanes.sh "$V5"
    python3 bench_lanes.py 1 memory >lanes_memory.csv
    export MALLOC_MMAP_THRESHOLD_=16777216 MALLOC_TRIM_THRESHOLD_=-1
    python3 bench_lanes.py 1 adaptive_memory >lanes_adaptive_memory.csv
    for i in 1 2 3 4 5; do
        for mode in plain clock adaptive; do
            taskset -c "$i" python3 bench_lanes.py "$i" "$mode" >lanes_${mode}_$i.csv
        done
    done
    for mode in plain clock adaptive; do
        python3 summarize_lanes.py lanes_${mode}_?.csv >lanes_${mode}_summary.csv
    done
    for i in 1 2 3 4 5 6 7; do taskset -c "$i" python3 pair_lanes.py "$i" >lane_pair_$i.csv; done
    python3 summarize_lane_pairs.py lane_pair_?.csv >lane_pair_summary.csv

All four uninstrumented variants passed 2,236 new lane cases per build with str and bytes, the 301 key cases and previous batch, classifier, nested, native and common suites under debug allocation and ASan/UBSan. Tests include every lane, short final groups, mixed widths around tile boundaries, hex, widened output, multiple instructions and fallback. Sanitizers exclude the prebuilt v5 objects and interpreter, and leak detection was off. Every benchmark compares output with CPython before timing.
