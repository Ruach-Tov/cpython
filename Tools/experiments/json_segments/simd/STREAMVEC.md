# Borrowing and bounded UTF-8 conversion in the same writev

This Linux CPython 3.12.16 experiment extends [gather](GATHER.md) to messages whose transformed portions exceed the original 4 KiB budget. The private API is `streamio.send(fd, obj, capacity=65536)`. Choose 1 KiB through 1 MiB. The default is an experimental setting.

## Contract

Use a blocking stream with an exclusive writer. The byte reference is `json.dumps(obj, ensure_ascii=False).encode("utf-8")`. The C writer accepts an exact dict containing up to 128 exact string keys and values of arbitrary length. It preflights surrogate ranges and pins all keys and values before releasing the GIL. Mutating the dict during transmission cannot invalidate the snapshot. Unsupported input returns False before writing and the Python wrapper delegates to [direct UTF-8](UTF8.md), which can allocate a whole document. No change to public JSON APIs or numeric instruction format.

[streamvec.h](streamvec.h) uses 64 iovecs, fixed arrays of owner pointers and one heap buffer reused across writes within a message. Ordinary ASCII runs of at least 1 KiB point into the source string. Shorter runs, JSON delimiters, escapes and UTF-8 transformations share the buffer. A four-byte-wide source containing an inline emoji needs conversion even for its ASCII subsequences. SIMD emission works in chunks that fit even at six bytes per code point. The writer drains on either capacity limit, handles interrupted and partial writes and waits for complete consumption before overwriting scratch. Kernel copying remains. I/O errors may leave a prefix at the peer. Never retry the whole document on that stream after failure.

## Results

Ratios above one favor the hybrid writer over a single direct UTF-8 bytes object sent via the Python writev wrapper. They include Python vs C dispatch and different traversal strategies. The first experiment compares [direct, gather, 4 and 64 KiB](stream-summary.csv). For 1 MiB inline, traced peaks were 1,048,728 bytes for both older writers and exactly 4,096 or 65,536 for the new ones. For 8 MiB inline the older paths reached 8,388,760 bytes and the hybrid peaks stayed fixed. These figures exclude inputs, fixed C stack space, retained source lifetimes and kernel storage. For a 1 MiB separate ASCII field with a small emoji field the earlier gather writer used just 444 traced bytes including descriptor handling. The new writer reserves its chosen buffer even there.

At 1 MiB with 64 KiB scratch, /dev/null speedups were 1.24× inline, 1.30× mixed and 1.48× dense emoji. Frequent escapes (newline and quote every 64 ASCII characters) regressed to 0.63×. /dev/null includes syscall overhead but cannot measure socket copying or backpressure. In this run mixed socket speedup was 0.44× [0.30, 0.79]. The separate size sweep below shows substantial variation across runs.

### Socket size sweep

Each cell gives paired speedup and a 95% bootstrap interval from the [1 MiB](stream-size.csv) and [8 MiB](stream-large.csv) runs. Mixed splits the payload evenly between pure ASCII and a string with an inline emoji, with an extra 1 KiB ASCII suffix field. Dense uses four UTF-8 bytes per character.

| Input | 64 KiB scratch | 256 KiB scratch | 1 MiB scratch |
|---|---:|---:|---:|
| 1 MiB inline | 0.76 [0.65, 0.88] | 0.92 [0.82, 1.10] | 1.25 [1.02, 1.35] |
| 1 MiB mixed | 0.74 [0.62, 0.85] | 1.07 [1.01, 1.17] | 1.20 [1.04, 1.40] |
| 1 MiB dense | 0.78 [0.67, 0.91] | 1.03 [0.82, 1.20] | 1.24 [1.11, 1.35] |
| 8 MiB inline | 0.69 [0.67, 0.79] | 0.66 [0.50, 0.77] | 0.87 [0.79, 1.01] |
| 8 MiB mixed | 0.73 [0.55, 0.81] | 0.57 [0.42, 0.61] | 0.75 [0.63, 0.89] |

A [diagnostic build](streamcounts.py) counted [writev attempts](stream-counts.csv) to /dev/null. At 1 MiB inline the four capacities from 4 KiB to 1 MiB needed 262, 17, 5 and 2 calls. Mixed needed 131, 9, 3 and 1. Separate needed one throughout. Socket short writes may increase counts. Larger buffers helped at 1 MiB but did not establish a general latency advantage. Retain gather for mostly borrowable data and use bounded streaming when limiting peak allocation matters.

## Verification and reproduction

Follow GATHER.md through gatherbuild.py on a compatible AVX-512 GIL build. Run without Python optimization flags. Both debug allocator and ASan/UBSan runs passed 1,300 exact comparisons including all Unicode scalar values plus fallback, signal interruption, dictionary mutation and error checks. Host and regpack.o uninstrumented, leak detection off.

    python3 streambuild.py
    PYTHONMALLOC=debug python3 streamcheck.py
    bash streamsan.sh
    python3 streamcounts.py > stream-counts.csv
    for pair in "2 7" "8 3"; do
        set -- $pair
        python3 streambench.py "$1" "$2" 25 > "stream-$1.csv"
        python3 streamsize.py "$1" "$2" 41 1048576 > "streamsize-$1.csv"
        python3 streamsize.py "$1" "$2" 21 8388608 > "streamlarge-$1.csv"
    done
    python3 streamstats.py stream-?.csv > stream-summary.csv
    python3 streamsizestats.py streamsize-?.csv > stream-size.csv
    python3 streamsizestats.py streamlarge-?.csv > stream-large.csv

Shared AMD EPYC 9V74 guest. Substitute available CPU IDs and adjust filename globs. Each pair uses a pinned sender and a separate pinned receiver. Timings in ns include serialization through acknowledgement over a local AF_UNIX stream socketpair. Each path gets a byte-checked warmup. Each block shuffles four writers and times one socket round trip per writer. The first experiment also times writes to /dev/null and measures tracemalloc peaks separately, with memory only for 8 MiB. The size sweeps measure socket latency only. Order between runs can vary. Statistics use median paired ratios across both pairs with 3,000 pooled block resamples, with no adjustment for multiple comparisons or scheduling correlations. These intervals describe local noise only. No TCP, TLS, network throughput or energy conclusions follow.
