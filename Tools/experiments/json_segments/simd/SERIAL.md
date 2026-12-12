# Can a synchronous JSON writer recover the 8 MiB socket regression?

[The previous hybrid writer](STREAMVEC.md) validates all wide strings before encoding. It borrows suitable ASCII runs and reuses a single scratch buffer across blocking writev calls. This follow-up keeps one sender, one buffer, and the same blocking API. A separate peer reads and acknowledges each message as in the original benchmark. No worker thread or asynchronous submission was added.

## Three experiments

1. [Replay](serialcontrol.py) prebuilt inline output. With encoding removed, the two sender CPUs spent median 7.29 and 10.50 ms sending 64 KiB chunks vs 2.54 and 2.37 ms for a single write. These timings include Python loop and wrapper overhead. The replay isolates submission boundaries from serialization but cannot attribute the difference to the kernel alone.
2. [Snapshot raw leaf metadata](serialbuild.py) under the GIL and detach once, reacquiring on EINTR to handle signals. In the [control results](serial-summary.csv), old64 and old1 use the original writer at 64 KiB and 1 MiB. New paths release once per message. Neither matched-capacity comparison established a wall-time gain on both workloads. This variant also changes leaf metadata access. The next experiment keeps the original GIL behavior.
3. [Fuse validation into the first buffer](firstbuild.py). Check non-ASCII SIMD lanes and scalar escapes and tails during emission. Track the current leaf and consumed code points. Before the first drain, check the unconsumed suffix and later fields for surrogates. After that, use the existing UTF-8 converter. This saves one read of already converted input and preserves strict errors before any bytes reach the descriptor. Even a drain caused by exhausting iovec slots performs the check.

## Primary 8 MiB comparison

The inline input is one wide string with a cat emoji in the middle. Mixed contains 4 MiB of borrowable ASCII, 4 MiB of ASCII followed by an emoji in one wide string, and another 1 KiB ASCII field. Direct produces one bytes object and passes it to the Python writev retry wrapper. Old1 and first1 reserve 1 MiB. Old4 and first4 reserve exactly 4 MiB + 4 KiB to leave room for syntax. Old4 changes only the permitted capacity. First paths use fused validation. The 4 MiB choice favors the mixed shape because all its transformed output fits at once. This is a fourfold increase over the old 1 MiB scratch limit.

[Primary results](first-summary.csv), 70 paired blocks. Ratios above one favor the fused writer. Brackets give 95% bootstrap intervals.

| Comparison | Inline wall | Mixed wall | Inline sender CPU | Mixed sender CPU |
|---|---:|---:|---:|---:|
| First1 vs direct | 0.89 [0.77, 0.97] | 1.04 [0.86, 1.12] | 1.03 | 1.05 |
| First4 vs direct | 1.13 [0.99, 1.20] | 1.29 [1.12, 1.48] | 1.20 | 1.39 |
| First4 vs old4 | 1.14 [1.08, 1.24] | 1.27 [1.08, 1.40] | 1.19 | 1.21 |
| First4 vs old1 | 1.28 [1.23, 1.42] | 1.26 [1.11, 1.47] | 1.21 | 1.36 |

The earlier severe mixed regression at 1 MiB scratch did not reproduce at the same magnitude. Old1 vs direct was 1.01 [0.95, 1.16] here. Compare matched blocks within a run instead of multiplying results across sessions.

## Repeat and neighboring sizes

[Independent run](neighbor-summary.csv) with 38 paired blocks per case, keeping capacity fixed at 4 MiB + 4 KiB. Unsuffixed labels identify the repeated 8 MiB case. Ratios compare first4 against direct for end-to-end latency.

| Payload | Inline | Mixed |
|---|---:|---:|
| 6 MiB | 1.30 [1.16, 1.41] | 1.50 [1.30, 1.78] |
| 8 MiB | 1.13 [0.82, 1.28] | 1.31 [1.20, 1.57] |
| 10 MiB | 1.07 [0.89, 1.20] | 1.14 [0.88, 1.22] |
| 16 MiB | 1.01 [0.90, 1.05] | 1.09 [1.01, 1.27] |

The 8 MiB mixed win repeated, including 1.19 [1.04, 1.35] vs equal-capacity old4. The inline improvement over direct remains uncertain at 8 MiB. As the transformed portion exceeds scratch, a smaller fraction avoids the extra validation read. The 16 MiB inline result is near parity. A general replacement for direct encoding at small scratch capacities is not established.

## Reproduction

Use the STREAMVEC.md scratch build on compatible Linux x86-64 with AVX-512 and CPython 3.12.16 (GIL). The build scripts generate sibling extensions from that pinned source. Existing APIs and the 16-bit plan are unchanged. The same flat exact string dictionary limits, owner pinning, failure behavior and blocking descriptor requirements apply. The firstio.send entry point defaults to 64 KiB. Pass 4198400 explicitly for first4.

    python3 serialbuild.py
    python3 firstbuild.py
    python3 widebuild.py
    PYTHONMALLOC=debug python3 serialverify.py
    bash serialsan.sh
    for pair in "2 7" "8 3"; do
        set -- $pair
        python3 serialcontrol.py "$1" "$2" 15 > "replay$1.csv"
        python3 serialbench.py "$1" "$2" 19 > "serial$1.csv"
        python3 firstbench.py "$1" "$2" 35 > "first$1.csv"
        python3 firstbench.py "$1" "$2" 19 --neighbors > "neighbor$1.csv"
    done
    python3 serialstats.py serial?.csv > serial-summary.csv
    python3 serialstats.py first?.csv > first-summary.csv
    python3 serialstats.py neighbor?.csv > neighbor-summary.csv

Use permitted CPU IDs and adjust filename patterns as needed. Both main variants passed the 1,300 exact cases, ownership, mutation, interruption, fallback and error tests plus 3,296 surrogate placements each under the debug allocator and ASan/UBSan. The host and regpack.o are uninstrumented and leak detection is off.

Raw files record nanoseconds. Each block shuffles the paths, times one round trip per path on a local AF_UNIX socketpair and separately measures sender process CPU time, including system time. Warmups are compared byte for byte. Timed messages are drained by length. Inputs are prebuilt. Marginal medians need not yield the paired ratio. Intervals use 3,000 pooled block resamples and omit corrections for multiple comparisons, temporal dependence and between-machine differences. The shared AMD EPYC 9V74 guest showed substantial scheduling noise. Results describe these workloads and this local socket setup only.
