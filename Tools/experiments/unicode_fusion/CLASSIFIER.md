# Classify once and copy ordinary groups

The private extension at 857d4f2 compares with d40e4bc on Linux x86-64 with AVX-512, GCC 14.2 and GIL CPython 3.12.16. These are microbenchmarks of nested transformations. No change to public str or CPython's ABI.

JSON needs controls, quote and backslash. HTML needs five punctuation marks. Only mixed paths need the union. The JSON prefix loop tests 64 bytes with three comparisons, one korq and one kortestq. The LLVM 19 experiment suggested merging the final OR with the zero test. Using the corresponding C intrinsic removed the seven kmovq transfers and six scalar ORs observed in the previous loop. The optional IR replaces only the prefix leaf. Median IR time / C time over 31 cases was 0.988 with retained heap memory and 1.009 with default allocation. Keep C as the default.

Sizing records up to 64 clean groups in the instruction's existing state union. For 999 fields each group holds up to 16. An exact ASCII slice with unchanged measured length passed through unchanged because every current substitution expands. Future filters that can shrink or replace at equal length must provide their own proof or disable this shortcut. The last proven immutable source can also be recognized by identity during sizing. Replay copies proven groups even when a different group needs widening. A dirty group goes through the usual filter. This adds no heap bitmap, extra scan or change to the 16-bit opcode.

## Paired CPU measurements

Each case has 1,022,976 payload characters, normally 999 distinct 1024-character slices. Shared repeats one reference. Before is the previous fused qse. Staged v5 runs s then j with a full intermediate. Both use the previous extension. Each cell gives reference CPU time divided by current C time, then the range of three process medians. Each process used nine randomized paired rounds on one pinned CPU, calibrated toward 4.5 ms per method. These are descriptive ranges on a noisy shared host. The time columns in the CSV are independently summarized and need not divide to the paired ratio.

| UTF-8 output unless marked | Before | Staged v5 |
|---|---:|---:|
| Shared clean | 6.99 (6.46–7.15) | 4.73 (4.32–4.95) |
| Distinct clean | 2.69 (2.49–2.82) | 1.99 (1.89–4.89) |
| Distinct clean str | 1.71 (1.67–1.96) | 2.20 (2.12–2.58) |
| Last byte newline | 2.24 (1.88–2.59) | 2.77 (1.72–3.01) |
| Every other byte newline | 43.25 (31.63–55.83) | 1.27 (0.94–3.52) |
| All newlines | 0.83 (0.80–1.05) | 1.07 (0.96–1.28) |
| Clean 64-byte fields | 1.71 (1.23–1.95) | 0.74 (0.53–0.95) |
| Random 0.1% escapes | 1.63 (1.59–2.03) | 0.88 (0.78–0.94) |

See warm_summary.csv for all 31 cases. Median ratios exceeded one in 30/31 against before and 24/28 against staged. The other staged losses were last quote in 64-byte fields and every 256th byte newline. The two deliberately mismatched punctuation tests exceeded 100× against before because irrelevant characters used to trigger scalar expansion. These are stress cases.

The table uses a 16 MiB glibc mmap threshold and disabled trimming to reduce allocator effects. In a separate 200-call clean control, staged v5 incurred 470–471 minor faults per call by default, 218 with the threshold alone and zero with both settings. Fused stayed near zero. See faults.txt and retained.txt for thresholds, bytes flag, method, microseconds and faults per call. These controls do not count faults in the sweep itself. Default results in class_summary.csv include allocator behavior. Distinct clean bytes still gained 2.65× against before and 1.91× against staged.

## Sampling

Linux SIGPROF samples are approximate instruction locations. The memcpy window covers the first KiB at the resolved address. Previous distinct input spent 601/728 samples in long_ascii. In final_ips.csv, 147/447 hit json_prefix and 180/447 the copy window. Shared input had 1/475 in json_prefix and 307/475 around copying. For one newline per block the pilot classifier (class_ips.csv) still had 92/470 samples in expand_char. Reusing v5 sizing and replay after the first dirty block of a single JSON layer removed those hits. Now replay accounts for 301 and json_remainder for 128. Wider output retains generic emission.

## Rejected shortcut

The previous loop could emit a repeated short escape pair for a uniform block. The new single-layer JSON path bypasses it. In a separate probe, routing the entire remainder back to that loop after a uniform first dirty block gave 0.94× on all newlines (0.89–1.14), 1.22× for one uniform block followed by plain text, 0.038× if followed by alternating text and newlines, and 0.089× for all NULs. The old scalar expansion loop is too costly when the following blocks differ or require hex. Keep uniform.patch unapplied. A future specialization should consume only proven short-pair blocks and return immediately to v5 on a mismatch.

## Reproduce

Follow [COMMON.md](COMMON.md) prerequisites in a scratch copy with absolute V5 and REPO paths. The IR comparison requires libLLVM.so.19.1. Both builds passed debug allocator checks on 4,231 slice programs plus text controls, 3,652 nested programs including boundaries, 1,000 native pages and the composition suite. C also passed with SANITIZE=1, libasan preloaded, PYTHONMALLOC=malloc and leak detection off. The interpreter and prebuilt v5 objects were outside sanitizer coverage.

    bash build.sh
    mkdir pre_class
    git -C "$REPO" archive d40e4bc:Tools/experiments/unicode_fusion | tar -x -C pre_class
    (cd pre_class && bash common.sh "$V5")
    bash common.sh "$V5"
    LLVM_PREFIX=1 bash common.sh "$V5"
    for dir in . llvm_class; do
        (cd "$dir" && PYTHONPATH=.. PYTHONMALLOC=debug python3 -X dev -c 'import _common;import test_classes,test_transform,test_native,test_common')
    done
    gcc -O2 -shared -fPIC ascii_sample.c -o ascii_sample.so
    python3 sample_classes.py > final_ips.csv
    python3 fault_check.py
    MALLOC_MMAP_THRESHOLD_=16777216 python3 fault_check.py
    for i in 1 2 3; do python3 sweep_classes.py "$i" > "sweep$i.csv"; done
    python3 summarize_classes.py sweep[123].csv > class_summary.csv
    mkdir uniform_class
    cp common.c common.sh transform.h builder.h runs.h producers.c uniform_class/
    (cd uniform_class && patch -p0 < ../uniform.patch && bash common.sh "$V5")
    export MALLOC_MMAP_THRESHOLD_=16777216 MALLOC_TRIM_THRESHOLD_=-1
    python3 fault_check.py
    for i in 1 2 3; do
        python3 sweep_classes.py "$i" > "warm$i.csv"
        python3 uniform_probe.py "$i" > "guard$i.csv"
    done
    python3 summarize_classes.py warm[123].csv > warm_summary.csv
    python3 summarize_classes.py guard[123].csv > guard_summary.csv

In guard_summary.csv only, before means the new C classifier and c means the rejected modification. The pilot profile predates the v5 remainder change and is retained as historical data.
