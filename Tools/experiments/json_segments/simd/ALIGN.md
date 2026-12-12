# Aligning recursive JSON functions

The 2,688-byte offset change in [RECORDS.md](RECORDS.md) is 42 whole 64-byte lines. It preserved the offset within each line. To test entry alignment separately, start from the combined SIMD and root cache build in [VECTORWIDTH.md](VECTORWIDTH.md).

| Variant | GCC 14.2 policy | np_visit | np_emit_leaf | np_emit | Extra bytes reported by size (text) |
|---|---|---:|---:|---:|---:|
| base | -O3 default | 0xcc90 | 0xcfc0 | 0xdf20 | 0 |
| half | aligned(32) on three functions | 0xcce0 | 0xd000 | 0xdf60 | 64 |
| line | aligned(64) on three functions | 0xcd40 | 0xd080 | 0xe000 | 192 |
| all64 | -falign-functions=64 on encoder translation unit | 0xd040 | 0xd380 | 0xe300 | 1216 |

Offsets above are from the zero-padding builds. [alignmap.csv](alignmap.csv) records nm offsets from all 48 shared objects. Each policy uses the same 12 linker padding choices from 0 to 3,776 bytes. Alignment changes relative placement and can also move other functions. Entry alignment alone does not align inner loops or ensure that a function spanning many lines fits in a cache.

## Reproduce

Use a scratch copy, GCC, GNU binutils, GIL CPython 3.12.16 and the existing AVX-512 setup. Run widthbuild.py first. Adjust CPU numbers to available cores.

    python3 alignbuild.py
    bash aligncheck.sh
    for c in 8 2 7; do
        taskset -c $c python3 alignbench.py > align$c.csv
    done
    python3 alignstats.py align[278].csv > alignsummary.csv
    for c in 2 8 7; do
        taskset -c $c python3 alignbench.py --confirm > confirmalign$c.csv
    done
    python3 alignstats.py confirmalign[278].csv > alignconfirm.csv

Measurements on shared AMD EPYC 9V74 guest vCPUs. Each block rotates four implementations through all four positions, with randomized starting order. CPU time per dumps is the median of four batches. Each batch has an untimed warmup. Controls use seven blocks per placement per CPU, records use 21 and the separate records-only repeat uses 61. Each build checked all six payloads against stock before timing.

Positive percentages mean more CPU time relative to base. Take the median of paired percent changes within each placement and CPU, then the median across CPUs for each placement. Report the median of these 12 values, the observed range and count below zero. The last columns summarize each CPU separately. Intervals use 5,000 percentile bootstrap resamples of the 12 placements. They describe sensitivity within the sample. These placements are deliberately selected, the vCPUs share a host and the controls had large timing outliers. The intervals cannot establish an effect across hardware. No hardware performance counters were available.

## Findings

On the 256-record payload the [first sweep](alignsummary.csv) gave +2.26% for targeted 64-byte alignment with a wide interval [−2.17, +5.20]. The [longer repeat](alignconfirm.csv) gave the following results.

| Policy | Change from base | 95% interval | Faster placements |
|---|---:|---:|---:|
| Targeted 64 | +1.02% | +0.12 to +2.51% | 2/12 |
| Targeted 32 | −0.58% | −1.92 to +0.25% | 8/12 |
| Encoder-wide 64 | +0.08% | −0.53 to +0.64% | 5/12 |

Keep the default for now. The wider sweep showed possible encoder-wide improvements on repeated dicts and mixed empty triples, but those controls need separate confirmation. The alignment variants are experimental only. At zero padding all three passed the nested, mutation, array, empty-option and numeric checks including the pre-existing dict subclass caveat in EMPTY.md.
