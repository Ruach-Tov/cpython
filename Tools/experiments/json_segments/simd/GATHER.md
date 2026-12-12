# Borrow ASCII runs for a blocking writev

This Linux GIL-only experiment extends [direct UTF-8 JSON](UTF8.md) with an explicit descriptor destination. Use `write_all(fd, parts(obj))` with exclusive access to a blocking stream. The expected bytes are `json.dumps(obj, ensure_ascii=False).encode('utf-8')` with default separators. There is no change to public APIs or the 16-bit numeric instructions.

[gather.h](gather.h) scans exact ASCII str objects with the existing SIMD escape classifier. Each ordinary run of at least 1,024 bytes becomes a read-only buffer exporter retaining a strong reference to its source. A fixed 4 KiB stack array collects punctuation, escapes, small runs and transformed fields. The planner copies these portions into small bytes objects between borrowed spans. For a separate cat emoji and an ASCII msg value the three lengths are 9, payload length and 17. With a newline and quote in the middle the five spans include a four-byte escape fragment. The kernel can still copy data.

The fast path accepts flat exact dictionaries of exact strings. If there are no qualifying runs, the 64-vector or scratch budget runs out, or the input is unsupported, [gatherio.py](gatherio.py) delegates the entire document to the prior bytes path before any I/O. One inline emoji makes the source string four bytes per code point even in its ASCII regions. A single-field guard avoids transforming such a value just to discard it. The fallback can allocate a full message. Borrowing can retain a large source for the duration of a slow send.

The wrapper advances across partial writes and retries the remaining suffix. Errors propagate and the peer may already have received a prefix. This interface does not support resumption after errors, concurrent writers, nonblocking I/O or TLS.

## Reproduction

Follow [UTF8.md](UTF8.md) through utf8build.py in the same Linux AVX-512 scratch build, retaining realize.so. Use available sender and receiver CPU IDs.

    python3 gatherbuild.py
    PYTHONMALLOC=debug python3 gathercheck.py
    bash gathersan.sh
    python3 gatherbench.py 2 7 51 > gather-2.csv
    python3 gatherbench.py 8 3 51 > gather-8.csv
    python3 gatherstats.py gather-?.csv > gather-summary.csv

[Raw blocks on CPU 2](gather-2.csv) and [CPU 8](gather-8.csv) feed the [summary](gather-summary.csv). Each preparation block rotates two list-producing paths through both positions. Each socket block rotates three send paths through all three positions, including one-buffer writev with the same retry wrapper. Starting order is shuffled. Socket timings include preparation through receipt of an acknowledgement from a separate process over an AF_UNIX stream socketpair. The receiver compares each warm-up message byte for byte and drains fixed lengths during timing. Reused inputs, warm caches and local scheduling differ from network service conditions.

Ratios are medians of paired block ratios with 95% percentile intervals from 3,000 pooled block resamples. Absolute times are marginal medians. Intervals describe local variation on a shared guest, with no correction for multiple comparisons. Peaks are tracemalloc measurements during preparation alone, excluding inputs, C stack scratch, descriptor conversion and kernel buffers. The 16-field workload splits the ASCII payload evenly and adds one emoji field.

## Results

CPython 3.12.16 on AMD EPYC 9V74. Ratios above one favor gather. The sanitizer build ran concurrently with part of the timing run. Socket scheduling varied considerably. Treat small effects as exploratory.

| Input | Preparation vs direct | Socket vs direct sendall | Socket vs direct writev | Peak traced bytes direct → gather |
|---|---:|---:|---:|---:|
| 1 KiB inline | 0.83× | 0.956 [0.833, 0.995] | 0.991 [0.907, 1.019] | 1158 → 1158 |
| 64 KiB separate | 1.28× | 1.054 [1.017, 1.091] | 1.047 [1.017, 1.080] | 74009 → 156 |
| 64 KiB sparse escapes | 1.22× | 1.053 [1.017, 1.138] | 1.074 [1.047, 1.127] | 74029 → 249 |
| 1 MiB separate | 1.37× | 1.012 [0.905, 1.194] | 0.997 [0.929, 1.158] | 1083545 → 156 |
| 1 MiB across 16 fields | 1.20× | 1.027 [0.984, 1.080] | 1.027 [0.986, 1.082] | 1057188 → 1630 |
| 1 MiB inline | 0.99× | 0.891 [0.844, 1.037] | 0.954 [0.881, 1.036] | 1048710 → 1048710 |

The strongest result is avoiding a payload-sized allocation for eligible messages. Preparation includes a specialized flat traversal, so the timings cannot isolate just the avoided copy. An exploratory 31-block run before the single-field guard gave 0.59× preparation for 1 KiB inline. With the guard dispatch still costs time. Consider selecting the destination during the existing traversal and using bounded transformation buffers for wide text.

Both the debug allocator and ASan/UBSan passed 3,331 differential cases plus ownership and simulated short writes. The host and regpack.o are uninstrumented. Leak detection was disabled.
