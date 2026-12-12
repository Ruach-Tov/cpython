# A 4 KiB timing pattern in the JSON encoder

![CPU time against displacement](lineplot.svg)

The scalar cached encoder from [RECORDS.md](RECORDS.md) serialized 256 records with empty fields. Each step shifts the same cache.o by 64 bytes while removing 64 bytes of padding after it. This keeps total padding fixed within a sweep. The script checks the offsets of np_visit, np_emit_leaf, np_emit and encoder_call, and verifies unchanged offsets for json_decimal, .rodata, .data and .got. Relative entry alignment is preserved. Different shared objects can have different absolute addresses.

## Prediction and fresh measurements

The initial sweep covered 128 positions, 0 to 8,128 bytes. The strongest nonconstant Fourier component of the ranked median times had a period of 64 lines. In 10,000 random label permutations the maximum over all tested frequencies gave p = 0.0002. The full profiles of the two pages were only weakly correlated (Spearman 0.218, two-sided permutation p = 0.088). A broad periodic component can recur even when individual offsets are noisy.

We used the first sweep to predict a slow region near displacement 10 lines and a fast region near 42, modulo 64. A second set of processes measured 256 positions, 0 to 16,320 bytes. This doubled total padding from 8 KiB to 16 KiB. The projection test used the initial phase before inspecting the new results.

| Positions | Fitted slow phase in lines | Amplitude (percentage points) | Peak to trough |
|---|---:|---:|---:|
| Initial 0–127 | 10.00 | 1.037 | 2.07 |
| Fresh 0–255 | 9.72 | 0.848 | 1.70 |
| Fresh 128–255 only | 7.81 | 0.651 | 1.30 |

The one-sided rank projection onto the predicted cosine gave permutation p about 0.0001 in the fresh run and in its new-offset subset. These are overlapping tests. The table gives the sinusoidal component of relative CPU time, not the difference between the best and worst observed locations. The plot uses medians grouped by four consecutive offsets and folded across pages. It does not show a fitted curve.

The three fresh guest CPU phases were 8.52, 11.35 and 20.49 lines. CPU 8 had the weakest amplitude at 0.32 points. This is evidence of page-relative timing sensitivity on one shared AMD EPYC 9V74 guest. It cannot distinguish instruction cache conflicts, branch prediction, front-end effects or other relative placements. No counters were measured. There is no proposed padding change.

## Method and reproduction

Start in the existing scratch build through recordbuild.py. Use GIL CPython 3.12.16, GCC 14.2, GNU binutils, NumPy and Matplotlib. This experiment uses cache.o and dec.o to revisit the original scalar regression. It does not benchmark SIMD float conversion. Run the first sweep before the second, which replaces the shared objects. CPU numbers are used as seeds and filenames.

    python3 linebuild.py 128
    for r in 1 2; do
        for c in 8 2 7; do
            taskset -c $c python3 linebench.py $r 128 > line-$c-$r.csv
        done
    done
    OPENBLAS_NUM_THREADS=1 python3 linestats.py line-{2,7,8}-1.csv line-{2,7,8}-2.csv
    python3 linebuild.py 256
    for c in 7 8 2; do
        taskset -c $c python3 linebench.py 3 256 > line-$c-3.csv
    done
    python3 lineconfirm.py
    python3 lineplot.py

The load order and each of 41 rounds were independently shuffled. Each position was checked against stock JSON before timing. After two warmups, six dumps calls were measured using thread CPU time. For each round divide by the median across positions and convert to percentage change. Take the median across rounds, then across process profiles. Inspect [initial](lineprofile.csv) and [fresh](linevalidation.csv) per-position summaries. The raw individual round files are generated locally. [Initial offsets](linemap128.csv) and [fresh offsets](linemap256.csv) are hexadecimal ELF offsets.

The permutation tests shuffle position labels, assuming exchangeability under the null. The initial test uses the largest squared Fourier magnitude of ranks excluding DC. The validation tests a single phase and frequency with ranks. The amplitudes and phases in the table use unranked median profiles. These tests assess association within these builds and do not establish a CPU-independent period or a causal hardware mechanism.
