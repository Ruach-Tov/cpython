# Single-pass sizing of ASCII slice tiles

At adbd7ef, build_tile.py creates independent experiments from the [batch builds](BATCH.md) and [phase timer builds](DIRTY16.md). Each direct build uses the same tape, output allocation, and replay source as its corresponding parent. Default code stays unchanged.

The old loop staged up to 256 pointer/length pairs and a parallel index array, classified the spans and remapped each dirty key. The new loop reads a tuple item, checks its type and width, loads each block with inactive bytes masked, counts expansion and records the field index, block offset and hex flag immediately. Four blocks per field and 64 fields per tile bound the scratch hits and local size sum. A failed trial discards the partial tape. The single retained hit array uses 4 KiB instead of 10 KiB across the previous three arrays. GCC's scan_fields stack reservation dropped from 0x2858 to 0x1048 bytes for keep and from 0x2848 to 0x1048 for compact. Heap tape layout and 16-bit instruction format are unchanged. Each vector still reads from just one field.

## Results

Linux x86-64 AMD EPYC 9V74, GCC 14.2, CPython 3.12.16, roughly 1 MiB payload, UTF-8 output. Values are paired before/after CPU time ratios. Parentheses give ranges of process medians, not confidence intervals. The host showed substantial variability.

| Dirty 16, one final newline per field | Full tape | Compact tape |
|---|---:|---:|
| Sizing alone | 1.215 (1.131–1.286) | 1.195 (1.156–1.396) |
| Emission alone | 0.914 (0.837–1.005) | 0.917 (0.889–0.949) |
| End to end, initial sweep | 1.058 (0.847–1.279) | 1.077 (0.975–1.209) |
| End to end, balanced repeat | 1.040 (0.965–1.096) | 1.093 (1.044–1.209) |
| Staged v5 / new, initial sweep | 0.747 (0.630–0.837) | 0.707 (0.652–1.038) |

The sizing gain persisted across all five processes. Replay measured slower in the instrumented comparison even though its source did not change. Code placement, cache behavior and measurement noise are possible causes. No causal attribution here. The seven-process repeat supports a small end-to-end improvement for compact and is less conclusive for full. The original regression against staged v5 remains.

Across 13 eligible workloads in the initial sweep the full format improved in 11, compact in 12. Median ratios were 1.148 and 1.088 respectively. Clean 16-byte sizing improved by 1.62× for both. Random-position newlines in 16-byte fields gave 0.977× end to end for both, with both ranges crossing one. That case was dominated by variable-length replay in the prior profile. At 256 bytes with final newline the overall gains were 1.191× full and 1.219× compact. The 1024-byte control bypasses the trial and is excluded from these counts.

Initial measurements use five pinned processes, 11 shuffled rounds, three or seven calls per method per round. Separate phase builds read thread CPU clocks. The uninstrumented repeat uses seven pinned processes with 31 balanced rounds. Each round randomly chooses ABBA or BAAB order with three calls in each position. Summaries take paired ratios within rounds then medians within and across processes. Independently summarized absolute times may give different ratios. Inputs, outputs and raw timings are described in the scripts. The staged reference uses the d40e4bc module with slice assembly followed by quoting.

## Reproduce

Follow BATCH.md and DIRTY16.md to create batch_keep, batch_compact, clock_keep, clock_compact, clock_stage, pre_class and the ABI readers in a scratch directory. V5 is an absolute path. Adjust CPU IDs to the allowed set.

    python3 build_tile.py "$V5"
    for d in direct_batch_keep direct_batch_compact; do
        (cd "$d" && PYTHONMALLOC=debug PYTHONPATH=.. python3 -X dev -c 'import _common;import test_tile,test_batch,test_classes,test_transform,test_native,test_common')
    done
    bash sanitize_tile.sh "$V5"
    export MALLOC_MMAP_THRESHOLD_=16777216 MALLOC_TRIM_THRESHOLD_=-1
    for i in 1 2 3 4 5; do
        for mode in clock plain; do
            taskset -c "$i" python3 bench_tile.py "$i" "$mode" >tile_${mode}_$i.csv
        done
    done
    for mode in clock plain; do
        python3 summarize_tile.py tile_${mode}_?.csv >tile_${mode}_summary.csv
    done
    for i in 1 2 3 4 5 6 7; do taskset -c "$i" python3 pair_tile.py "$i" >pair_tile_$i.csv; done
    python3 summarize_pairs.py pair_tile_?.csv >pair_tile_summary.csv

Both direct formats passed 301 new key cases for str and bytes and the existing batch, classifier, nested, native and common suites under the debug allocator and ASan/UBSan. Leak detection was disabled and the interpreter and prebuilt v5 objects were outside sanitizer coverage.
