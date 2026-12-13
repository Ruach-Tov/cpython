# Packing variable-width ASCII slices

The baseline is the adaptive build from [unicode-fusion-v2](https://github.com/Ruach-Tov/cpython/tree/unicode-fusion-v2/Tools/experiments/unicode_fusion), verified at 0b92534. The private extensions built by build_variable.py use the same interpreter, v5 objects and producer as the [fixed-width study](LANES.md). The experiment measures slicing many strings, concatenating them, JSON quoting the entire result once and emitting UTF-8 bytes. These are not general json.dumps benchmarks. The default extension remains unchanged.

## Result

The prior alternating 16/32/48/64 workload puts a quote in the last byte of every field. It previously missed the regular group path on every tile. The new classifier reads 15,985 packed blocks instead of 25,576 per-field blocks, with all 64 lanes active. With irregular widths, only the final block of each tile needs padding.

The focused repeat below used seven pinned processes, each with 21 randomly ordered ABBA or BAAB rounds per reference, two calls per position. Ratios are reference process CPU time divided by candidate time, paired within each round, then summarized by the median within each process and across processes. Parentheses give the range of process medians. The candidate is the vector variant. Staged v5 performs s then j using the d40e4bc module. The host was shared, with separate sanitizer work during the repeat.

| Case | vs v2 | vs staged v5 |
|---|---:|---:|
| Alternating 16/32/48/64 | 1.534 (1.292–2.124) | 1.301 (1.071–1.559) |
| 5–27, random newline position | 2.723 (2.341–3.553) | 1.504 (1.373–1.605) |
| 5–27, final NUL | 1.199 (1.177–1.293) | 1.085 (0.923–1.152) |
| Fixed 64, final newline | 1.108 (0.961–2.591) | 1.084 (0.882–1.589) |

The fixed 64 control bypasses packing. The initial 0.909 ratio against v2 did not reproduce consistently. Neither a gain nor a loss there is established. The NUL comparison against staged is also inconclusive. The ranges are descriptive, not confidence intervals.

## What is packed

A tile contains up to 64 fields. An exact compact ASCII payload of 0–64 bytes fits alongside its neighbors in an aligned 4 KiB stack array. Both the gather and the output copy use only the live lanes of each field. The load/store mask is bounded to 64 bytes. After gathering, vector classification runs across field boundaries. The final partial vector is padded with ordinary bytes. Sizing stores one full dirty record per block containing escapes. A key identifies the packed block within the tile using the existing first-field index plus the block number. At most one block per field is needed on average within a tile, so key ranges never overlap.

The existing snapshot keeps source strings alive and immutable through replay. Clean tiles copy directly to the destination. Dirty tiles are gathered again into reusable scratch, then replayed with saved escape positions. The packer deliberately spends extra local copies on dirty data to avoid per-field scalar work. The scratch array is reused across tiles. The full output and mask tape are separate. The existing 1 MiB record cap and overflow checks apply. The opcode remains 16 bits and the public ABI is unchanged.

A zero-mask marker selects the prior per-field algorithm locally for a tile containing an ASCII payload of 65–256 bytes. Larger or unsupported inputs can cause a full retry. The first field must be short. If the first eight payloads are uniformly 16, 32 or 64 bytes, the v2 path handles the entire batch. A later change in width can therefore miss packing. Existing minimum batch size, initial repeated-reference shortcut and one-layer JSON restrictions still apply. Widened str output uses generic replay.

## Sweep

Five pinned processes, eleven shuffled rounds of three calls, GIL CPython 3.12.16, GCC 14.2, AVX-512, AMD EPYC 9V74. Trimming and the glibc mmap threshold matched the prior studies. Each benchmark checks the output against CPython before timing. Short and hex repeat inputs use a separate sample of the same distribution.

| Variant | Packing | Handling one short escape in a block | Median vs v2 | Median vs staged |
|---|---|---|---:|---:|
| libc | memcpy | Existing emitter | 0.97 | 0.76 |
| mask | Masked load/store | Existing emitter | 2.11 | 1.79 |
| vector | Masked load/store | SIMD send32 | 2.10 | 1.78 |

Medians above give each of the 16 variable workloads equal weight and exclude three fixed controls. Both masked variants had favorable median ratios against v2 for all 16 cases. Their aggregate results are close. The data support masked gathering, with no broad case for one singleton strategy. The vector variant is used for the detailed follow-up.

| Sweep case | Vector vs v2 | Vector vs staged |
|---|---:|---:|
| 1–15, random newline | 4.30 | 1.97 |
| 5–27, clean | 2.31 | 2.07 |
| 5–27, random newline | 3.48 | 1.67 |
| 1–64, random newline | 2.35 | 1.89 |
| 5–27, final 65-byte exception appended | 3.91 | 1.69 |
| Occasional 91-byte exceptions | 1.77 | 1.29 |
| Synthetic log fragments | 1.48 | 1.26 |

The log test forms one quoted string from 16,000 rows of separate ID, path, status and duration fragments. See variable_summary.csv for all process ranges. Absolute medians are summarized independently from paired ratios.

The raw CSV columns blocks and old_blocks are calculated counts for ideal tile packing and individual-field classification. They are not hardware counters and do not represent dispatch for fixed or exceptional tiles. For ordinary mixed, tiny, short and wide cases, payload bytes divided by (64 × packed block count) gives 100%, 94.2%, 97.0% and 98.6% utilization respectively. These percentages refer to classification alone.

## Peak traced heap

| Workload | v2 | Vector | Staged v5 |
|---|---:|---:|---:|
| Alternating widths | 1,777,603 | 1,515,459 | 2,105,708 |
| Random position, 5–27 | 2,644,359 | 1,857,927 | 2,138,436 |
| Random position, 1–15 | 2,136,985 | 1,350,553 | 1,153,768 |
| Synthetic log | 1,789,691 | 1,527,547 | 1,548,260 |

Bytes from tracemalloc include output and the list snapshot, excluding input construction, untracked allocations and native stack. The 4 KiB staging array is only part of the stack footprint. In particular a temporary record array and the exceptional tile helper also consume stack. For the two tiny workloads with an escape in every field, the new peak exceeds staged by 17.1% despite a 36.8% reduction vs v2. The peak never exceeded v2 in the measured sweep.

## Reproduce

Start with the [v2 setup](LANES.md), including lanes_adaptive, pre_class and both ABI readers. Set V5 to the absolute v5 scratch directory. Use a scratch tree, and adjust CPU IDs for the host.

    python3 build_variable.py "$V5"
    bash check_variable.sh "$V5" mask libc vector
    bash run_variable.sh
    SANITIZE=1 bash check_variable.sh "$V5" vector mask libc
    export MALLOC_MMAP_THRESHOLD_=16777216 MALLOC_TRIM_THRESHOLD_=-1
    for i in 1 2 3 4 5 6 7; do
        taskset -c "$i" python3 pair_variable.py "$i" >variable_pair_$i.csv
    done
    python3 variable_pairs_summary.py variable_pair_?.csv >variable_pair_summary.csv

All three variants passed 2,363 new variable cases per build, including tails, escapes at each lane, exceptional tiles, mask capacity, repeated instructions, widening and error paths. The v2 lane, tile, batch, classifier, nested, native and common suites also passed. Both debug allocator and ASan/UBSan runs succeeded. Leak detection was disabled and prebuilt v5 objects and the interpreter were outside sanitizer coverage.
