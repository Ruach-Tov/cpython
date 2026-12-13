# Retaining dirty masks across JSON slice walks

These are isolated extension builds at 4d065f5. The default fused implementation stays at 5496ecd. The experiment addresses one JSON quote layer over a tuple snapshot of exact ASCII slices. All results are CPU microbenchmarks of the private extension. No public CPython ABI changes.

## Representation

The sizing loop processes tiles of 64 fields. Up to four 64-byte spans per field fit in fixed scratch arrays (10 KiB total on the stack). Partial vectors use masked loads with inactive lanes filled with ordinary ASCII. Each dirty span contributes one bit per escape and one flag indicating whether hex output is needed. Each substitution adds one byte, with four more for a hex escape. The replay loop copies ordinary runs directly, uses the saved lane positions for sparse and hex escapes, and uses v5 send32 for multiple short escapes. The underlying snapshot owns the sources. The existing instruction union holds the tape pointer and the opcode remains 16 bits.

The keep build stores a 64-bit key and a 64-bit mask per dirty block. The compact build encodes a singleton mask as a six-bit lane in one 32-bit word. Multiple escapes add two words for the mask. Clean data needs no tape allocation. Tape storage grows geometrically and is limited to 1 MiB of records plus a header per instruction. An unsupported field, failed optional allocation or capacity limit discards the trial and uses the previous implementation. Very late fallback can duplicate sizing work. Compact keys limit a batch to 2^22 fields.

Eligibility starts at 16 fields with payloads up to 256 bytes. Three identical initial object references select the old identity shortcut. Other transformations keep their existing paths. A widened str destination retains generic replay. Longer JSON fields can now test an ordinary tail after full clean vectors with one masked load. Dirty tails outside the batch retain the existing fallback.

## Separating the effects

Seven pinned processes, nine shuffled rounds per case, approximately 1 MiB of input and UTF-8 output. Linux x86-64 AMD EPYC 9V74, AVX-512, GCC 14.2, LLVM 19 and GIL CPython 3.12.16. Glibc allocation settings follow [the classifier control](CLASSIFIER.md). Ratios are reference time divided by keep time within each round, then medians within and across processes. Ranges are min and max of process medians on a noisy shared host. Independent time medians need not divide to the paired ratio.

| Case | Default fused | Staged v5 | Rescan | Remask |
|---|---:|---:|---:|---:|
| Clean 63 | 6.73 | 1.20 | 1.45 | — |
| Clean 64 | 1.59 | 1.15 | 1.21 | — |
| Clean 65 | 1.70 | 1.04 | 1.43 | — |
| Clean 511 | 2.47 | 1.59 | — | — |
| Dirty 16 | 3.06 | 0.55 | 1.23 | 1.15 |
| Dirty 63 | 9.97 | 1.05 | 1.42 | 1.26 |
| Dirty 64 | 2.14 | 1.06 | 1.31 | 1.31 |
| Dirty 65 | 1.81 | 0.87 | 1.21 | 1.10 |
| Dirty 129 | 1.70 | 1.24 | 1.64 | 1.20 |
| Mixed dirty widths | 3.97 | 0.75 | 1.15 | 1.26 |
| Alternating newlines | 2.22 | 1.20 | 1.26 | 1.35 |
| Random position and escape type | 1.50 | 1.15 | 1.27 | 1.43 |

Dirty widths have a final newline in every field. Mixed dirty uses a final quote. Rescan rebuilds the spans and recomputes the tile on replay without keeping a tape. Remask keeps the same tape, block addresses and hex flags but reconstructs the lane mask on dirty blocks. It isolates the benefit of consuming lane bits with the storage cost held constant. Clean inputs have no dirty bits to remask.

Across the nine cases with escapes in every field (the eight above plus NUL), the median ratios were 1.26 against remask and 1.27 against rescan. All nine point estimates favored retaining masks. Dirty 64 ranged from 0.83 to 3.08 against remask and 1.05 to 1.81 against rescan. Alternating newlines ranged from 1.05 to 1.51 against remask. Dirty 64 against staged ranged from 0.76 to 1.88, so the small lead over staged is inconclusive.

Across 24 cases, 21 point estimates beat default fused (median 2.06), 20 beat staged (median 1.15). The staged losses were clean 16, dirty 16, dirty 65 and mixed dirty. Dirty 16 and mixed dirty stayed behind staged in every process. Clean 256, 257 and shared had ratios below one against default fused. The 1024-byte control gave 1.02 (0.61–2.27). See batch_summary.csv for every range. These results do not justify a universal switch.

## Memory and code generation

Peak tracked bytes from tracemalloc excluding input construction, including output and list snapshot. Native stack and untracked allocations are excluded.

| Workload | Rescan | Keep | Compact | Staged |
|---|---:|---:|---:|---:|
| Clean 64 | 1,150,923 | 1,150,923 | 1,150,923 | 2,080,004 |
| Dirty 64 | 1,166,907 | 1,429,067 | 1,232,459 | 2,095,988 |
| Dirty 16 | 1,598,475 | 2,647,067 | 1,860,635 | 2,143,940 |

Compact reduces singleton record storage by 75%. In a separate 14-case sweep compact time divided by keep time had median 1.015. All 14 process ranges crossed one. The compact case is strongest on memory.

LLVM hoists all seven broadcasts outside the loop and uses a masked blend with memory plus kortestq. GCC hoists six and leaves one in the dirty path. Median IR time / C time was 1.031 across 24 cases. Keep C as the reference. Linux SIGPROF on clean 64 placed 56/493 samples in batch_masks and 86/493 in emit_fields. Dirty 64 placed 67/485 in classification and 210/485 in emission. The memcpy window is approximate. The next target is short dirty emission, especially tiny per-field copies.

## Reproduce

Follow [CLASSIFIER.md](CLASSIFIER.md) for the scratch build, including the default extension, pre_class at d40e4bc, the ABI readers, ascii_sample.so and an absolute V5 path. The LLVM probe requires libLLVM.so.19.1. Adjust CPU numbers to the allowed set.

    python3 build_batch.py "$V5"
    python3 compact_build.py "$V5"
    for d in batch_keep batch_rescan batch_remask batch_ir batch_compact; do
        (cd "$d" && PYTHONPATH=.. PYTHONMALLOC=debug python3 -X dev -c 'import _common;import test_batch,test_classes,test_transform,test_native,test_common')
    done
    bash sanitize_batch.sh "$V5"
    export MALLOC_MMAP_THRESHOLD_=16777216 MALLOC_TRIM_THRESHOLD_=-1
    python3 memory_batch.py >batch_memory.csv
    for i in 1 2 3 4 5 6 7; do
        taskset -c "$i" python3 bench_batch.py "$i" >batch$i.csv
    done
    python3 summarize_batch.py batch?.csv >batch_summary.csv
    PYTHONPATH=batch_keep python3 -P sample_batch.py >batch_ips.csv
    for i in 1 2 3 4 5 6 7; do
        taskset -c "$i" python3 bench_batch.py "$i" compact >compact$i.csv
    done
    python3 summarize_batch.py compact?.csv >compact_summary.csv
    objdump -d -Mintel --disassemble=batch_masks batch_keep/_common*.so
    objdump -d -Mintel --disassemble=batch_masks batch_masks.o

All five builds passed 1,839 new paired str/bytes cases, 4,231 slice programs plus text controls, 3,652 nested cases, 1,000 native pages and the common suite. Tests cover partial vectors, mixed widths, hex escapes, multiple instructions, widening, unsupported objects and the 65,536-record limit for the full tape. Both retained C variants passed ASan and UBSan with leak detection disabled. Prebuilt v5 objects and the interpreter were outside that instrumentation.
