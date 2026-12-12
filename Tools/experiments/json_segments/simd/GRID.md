# Independent function placement in the JSON encoder

This extends [the 64-byte sweep](LINES.md). The earlier experiment displaced the encoder as a unit. Here V means np_visit (sizing), L means np_emit_leaf (writing scalar values and keys), and E means np_emit (recursive output). Each pair sweeps a 16 by 16 grid. Each axis advances four 64-byte lines at a time, from 0 through 60 lines of additional displacement. A cell represents a whole-document timing.

![Paired placements](gridplot.svg)

## Design

Compile the scalar cached empty-root variant to GCC assembly once. Insert 4 KiB of unused space around each of the three hot bodies, split between its front and back. Every body has a constant budget, so moving one leaves the others stationary. Cold sections stay separate. Calls and other PC-relative references are resolved by the assembler and linker at each position. No padding executes on entry. This diagnostic adds 12 KiB of text and does not change the default encoder.

With all displacements zero, the hot entries were at ELF offsets 0xcc50, 0xdf80 and 0xfee0. The 768 pair cells require 721 different shared objects because the axes intersect. [The build map](gridmap.csv) checks every requested displacement and invariance of the remaining entry, encoder_call, json_decimal, .rodata, .data and .got offsets. Different shared objects may load at different absolute addresses.

Each pair uses two passes on each of three shared EPYC 9V74 guest vCPUs. Every session starts a new CPython 3.12.16 process, shuffles load order and checks every cell against stock for the 256 records and a mixed probe. Each record has an id, empty attributes dict, empty tags list and empty errors tuple. Each of 25 independently shuffled rounds covers all 256 cells. After two warmups, time five calls to json.dumps with thread CPU time. No concurrent benchmark sessions. Across both passes there are 115,200 timed batches.

For each round, divide by its median across cells and express the difference as a percentage. Take cell medians over rounds, then over three CPUs per pass. The bottom row shows the six-session median after subtracting typical row and column effects with eight rounds of median polish. An interaction is a departure from those separate effects. Colors saturate at ±4 points. The axes show extra lines relative to each function's own starting position. A common displacement difference describes a diagonal, including wraparound modulo 64 lines.

## Reproduction

Use the same Linux x86-64 scratch build as [RECORDS.md](RECORDS.md) through recordbuild.py, including emptyfast.c, dec.o and regpack.o. GCC 14.2 assembly labels are assumed. The scripts use NumPy and Matplotlib. Adjust CPU IDs consistently in the shell and gridstats.py for other machines.

    python3 gridbuild.py
    bash gridrun.sh
    python3 gridstats.py > gridresults.txt
    python3 gridtest.py > gridtests.txt
    python3 gridplot.py
    for c in 2 7 8; do
        taskset -c $c python3 gridfollow.py > follow-$c.csv
    done
    python3 followstats.py > followresults.txt

[Cell summaries](gridprofile.csv) retain all six per-session medians. Individual batch CSVs are regenerated locally. The first pass ranks cells, then the second measures the median time difference between the predicted slowest and fastest quarters. Spearman correlations compare the same positions across passes. One-sided permutation tests use 9,999 random relabelings of rows and columns (or of the one-dimensional profile) in pass two. Treat these as exploratory. They assume exchangeable position labels, test several related hypotheses and cannot identify a hardware cause.

## Result

| Pair | Rank correlation between passes | Slow minus fast quarter on pass two (points) | Residual rank correlation | Relative displacement rank correlation |
|---|---:|---:|---:|---:|
| V × L | 0.139 | 0.412 | 0.150 | −0.032 |
| V × E | 0.256 | 0.974 | 0.183 | −0.112 |
| L × E | 0.148 | 0.464 | 0.146 | −0.138 |

V × E showed the strongest agreement, though still modest. Its residual test gave p = 0.003. Grouping residuals by displacement difference modulo 64 lines gave little predictive value for any pair. The earlier whole-encoder 4 KiB signal does not reduce to a clear preferred separation between these entry points at this resolution.

## Checking exceptional cells

For each pair choose the two rows and columns maximizing the difference of row contrasts in the pooled residual grid. This selects extremes, so use new processes for measurements. For cell times A, B in the first row and C, D in the second, compare the two diagonals using 100 × (sqrt(AD / BC) − 1). This cancels purely multiplicative row and column costs. Each block balances call order using four rotations. Report the median of the three CPU medians. The 95% intervals resample blocks within each CPU 5,000 times and keep the CPUs fixed.

| Pair | x lines | y lines | 61-block diagonal contrast, % (95% interval) |
|---|---|---|---:|
| V × L | 20, 4 | 40, 44 | −0.24 [−2.24, 3.89] |
| V × E | 20, 40 | 8, 56 | 5.12 [0.79, 8.69] |
| L × E | 0, 52 | 44, 56 | 0.11 [−3.62, 3.33] |

The strongest pair got a second check with shuffled module load order, a new ordering seed and 161 blocks per CPU.

    for c in 8 7 2; do
        taskset -c $c python3 gridfollow.py --repeat > repeat-$c.csv
    done
    python3 followstats.py --repeat

The V × E contrast repeated at **8.42% [7.02, 11.23]**. The individual CPU estimates were 8.42%, 10.81% and 8.16%. One cell explains much of it. At V=40, E=56, time exceeded V=40, E=8 by 17.71%, 18.59% and 20.60% on CPUs 2, 7 and 8 respectively (median of paired D/B changes). At V=20 the same E shift had a much smaller effect. L remained fixed at zero throughout. The signal describes a costly combination on this build and guest. It does not imply a comparable improvement over the unmodified encoder or establish a specific hardware mechanism.
