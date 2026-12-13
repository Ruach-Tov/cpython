# Short JSON fields

At 2d20187, 15,984 distinct bracketed strings yield 1,022,976 ordinary ASCII payload bytes after slicing. The fused qse operation returns UTF-8 bytes. Staged v5 uses s then j in the d40e4bc module. These are private extension microbenchmarks on GIL CPython 3.12.16, GCC 14.2, AVX-512, AMD EPYC 9V74. No default code changed.

## Diagnosis

The seven focused processes each ran 31 randomized rounds pinned to a different logical CPU. Times are process CPU microseconds per call, summarized independently. Ratios use paired times within each round, then the median within each process and across processes. Ranges span process medians and are descriptive.

| Method | µs | Current fused / method | Staged / method (range) |
|---|---:|---:|---:|
| Current fused | 397 | 1 | 0.737 (0.723–0.786) |
| Staged | 306 | 1.356 | 1 |
| Copy probe | 355 | 1.119 | 0.806 (0.756–0.884) |
| Sizing probe | 228 | 1.705 | 1.291 (1.141–1.475) |
| Both | 221 | 1.684 | 1.272 (1.155–1.384) |

The staged slice alone was 173 µs and quoting an already contiguous string was 87 µs. These standalone controls omit intermediate interactions and should not be added to predict the staged result. The sizing change accounts for most of the opportunity. No convincing incremental win for adding the copy change to sizing.

In four CPU seconds of separate Linux SIGPROF sampling, 434/981 fused samples landed in filtered_string, filtered_ascii and json_prefix, versus 93/981 near memcpy. The last-newline control had 422/988 in those three functions. Staged had 161/919 in vsize and 274/919 near memcpy. Copy attribution uses a 1 KiB window at the resolved libc address. Instruction offsets are approximate. Disassembly shows three broadcasts, a vector loop and vzeroupper on each json_prefix call for just one block. The isolated sizing probe moves a single vector check into filtered_slices for exact ASCII fields of 1–64 bytes under one JSON layer. Short tails use masked loads padded with ordinary bytes. It keeps identity reuse and existing clean-group proofs. Dirty fields still enter the generic path. Broadcasts remain in the generated probe. The combined clean run had zero samples in those three helpers and 242/943 near memcpy. The copy probe moves the destination width test outside each clean group's loop and retains bounds checks.

## Width sensitivity

The separate five-process sweep (nine rounds each on the lowest available CPU) was noisier. It gave 0.763× staged at 64 bytes for current fused, range 0.504–1.089, and 1.096× for both, range 0.992–1.424. This prompted the focused repeat above. At 63 bytes, 787/997 samples landed in filtered_ascii, which scans lengths below 64 one byte at a time. Both probes together gave 7.06× current fused (5.68–10.53) and 1.44× staged (1.13–2.39). At 16 and 32 bytes they gave 2.78× and 3.81× current fused. Mixed widths improved 3.04×. One final newline in the 64-byte case improved 1.61×.

Keep the changes experimental. A newline in every field gave only 0.47× staged with both probes and 0.92× current fused. The extra dirty classification deserves attention. At 65 bytes both probes reached only 0.83× staged. The 1024-byte control gave 0.74× current fused (0.37–1.01) despite no short-vector work. Recheck longer fields before integrating. A separate short-field loop could retain masks for dirty fields and keep the long loop intact.

## Reproduce

Use the scratch build and pre_class baseline from [CLASSIFIER.md](CLASSIFIER.md), with absolute V5. All three variants passed the debug allocator suites below. Benchmarks also check outputs against CPython before timing. The allocator controls reduce first-touch variability.

    python3 build_short.py "$V5"
    for d in short_size short_copy short_both; do
        (cd "$d" && PYTHONPATH=.. PYTHONMALLOC=debug python3 -X dev -c 'import _common;import test_classes,test_transform,test_native,test_common')
    done
    export MALLOC_MMAP_THRESHOLD_=16777216 MALLOC_TRIM_THRESHOLD_=-1
    gcc -O2 -shared -fPIC ascii_sample.c -o ascii_sample.so
    python3 sample_short.py fused >short_ips.csv
    PYTHONPATH=pre_class python3 -P sample_short.py staged >stage_ips.csv
    PYTHONPATH=short_both python3 -P sample_short.py fused >both_ips.csv
    python3 sample_short.py fused 63 >tail_ips.csv
    for i in 1 2 3 4 5; do python3 bench_short.py "$i" >short$i.csv; done
    python3 summarize_short.py short?.csv >short_summary.csv
    for i in 1 2 3 4 5 6 7; do taskset -c "$i" python3 bench_short.py "$i" focus >focus$i.csv; done
    python3 summarize_short.py focus?.csv >focus_summary.csv

Adjust CPU numbers to the allowed set. The sweep holds payload near 1 MiB and rounds down to full fields. The mixed case repeats 16, 32, 48 and 64 bytes 6,394 times.
