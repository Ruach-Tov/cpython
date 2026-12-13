# Plain ASCII regression profile

Historical probes require the source layout at d40e4bc. See [the follow-up](CLASSIFIER.md) for the current implementation.

The dominant cost is classifying the same ordinary bytes on both passes with the full JSON and HTML test. The production experiment at 548b35e remains unchanged. A separate instrumented build tests possible remedies.

## What was profiled

The input to qse is 999 bracketed fields with 1024 ordinary ASCII characters each, sliced with [1:-1], concatenated and JSON quoted. That gives 1,022,976 payload bytes plus two quotes. The staged comparison uses the same original _common module for the inner s operation and outer j operation, exactly as in bench_transform.py. Each staged call produces two complete outputs in sequence. The original list comprehension constant-folds the bracketed literal on CPython 3.12.16, so all 999 entries refer to one object. The distinct control constructs 999 equal strings at runtime and checks identities.

CPU speed ratios are paired staged time divided by method time. Each entry below is the median of three process medians with eleven randomized rounds each. Parentheses show the range of the process medians. These are descriptive ranges on a noisy shared AMD EPYC 9V74 Linux x86-64 host.

| Input | Original fused vs staged | Diagnostic JSON scan once vs staged |
|---|---:|---:|
| Shared, str | 0.64× (0.62–0.64) | 2.01× (1.98–2.05) |
| Shared, UTF-8 | 0.70× (0.63–0.75) | 1.71× (1.48–2.02) |
| Distinct, str | 0.79× (0.70–0.85) | 1.93× (1.74–2.09) |
| Distinct, UTF-8 | 0.72× (0.56–0.76) | 1.80× (1.68–1.92) |

The previous UTF-8 ratio was 0.59×. The magnitude varies. All three reruns showed a slowdown with either ownership pattern. Both original end-to-end modes run in the untouched binary. Diagnostic modes have timer probes and different code layout.

## Where CPU time goes

On the original UTF-8 path, periodic SIGPROF instruction pointer samples landed inside long_ascii 517/621 times (83.3%) for shared strings and 601/728 (82.6%) for distinct strings. On the staged path 531/676 and 493/643 samples fell within the first 1024 bytes from the resolved libc memcpy address. That interval is a rough indication of copy activity and may contain neighboring routines. The sampler has no hardware counters. Sampled PCs cannot assign a stall precisely to one instruction.

The GCC 14.2 -O3 disassembly of long_ascii has seven AVX-512 byte comparisons per ordinary block. JSON needs bytes below 32, double quote and backslash. The superset adds ampersand, apostrophe, less-than and greater-than for HTML. The compiler emits seven kmovq transfers from mask registers and a chain of six scalar ORs. Across the two input patterns 249 samples were at offset +0x152, the last OR in this build. With 15,984 full 64-byte blocks per pass, this is 31,968 classifications and 223,776 vector comparisons before counting tails. No characters need escaping.

| Distinct fields, UTF-8 | Sizing µs | Allocate µs | Emit µs | Total µs | vs staged |
|---|---:|---:|---:|---:|---:|
| Original fused, uninstrumented | | | | 289.0 | 0.72× |
| Original scan in probe build | 116.3 | 0.62 | 153.6 | 291.7 | 0.70× |
| Reuse original sizing result | 111.9 | 0.56 | 49.9 | 170.1 | 1.07× |
| JSON-only scan twice | 58.8 | 0.40 | 108.7 | 172.0 | 1.18× |
| JSON-only scan once | 44.2 | 0.34 | 50.2 | 110.2 | 1.80× |

CLOCK_THREAD_CPUTIME_ID probes bracket entire passes. Allocation measures creating the output object. First-touch costs can occur during emission. Totals also include call overhead, snapshots, cleanup and release. Each column is summarized independently. Timers, warm allocator state, and independent medians prevent exact addition. The join and quote rows in ascii_summary.csv time individual stages using a prebuilt input for the second call. Use v5 for the actual end-to-end timing. The diagnostic JSON predicate also simplifies dispatch and handles copying outside its scan loop, so the gains cannot all be credited to removing four comparisons.

## What the controls show

- Reuse verifies exact ASCII fields and compares their total raw length with the measured JSON content length. JSON escaping cannot shorten an ASCII string. Equality proves ordinary output, allowing replay by copy. This probe includes a second metadata traversal.
- JSON-only scan twice verifies the whole batch on each pass. JSON-only scan once records the proof on the existing instruction and replays directly. Neither retains a mask per block. If verification fails, the generic path handles the batch. A last-field failure can pay for an additional prefix scan.
- Identity mode skips consecutive repeated string objects after proving them clean. It reached 4.55× staged on shared UTF-8. The identity shortcut does not apply to distinct fields. The recommended first experiment is the single scan without relying on aliasing.
- Holding payload fixed and using one contiguous field still gave 0.61× staged on UTF-8. With 15,984 fields of 64 characters, that fell to 0.40×. Per-field overhead matters at small widths but cannot explain the single-field regression.

The next step is an uninstrumented candidate with the clean-batch proof and tests across escape density, late failures, short fields, Unicode widening and mixed filters. The current probe applies only to a single JSON layer over slice batches. It leaves the existing builder and full transform path untouched.

## Reproduce

Start from the [existing nested build](TRANSFORMS.md) with an unstripped _common extension. Use a disposable single-threaded process with no other SIGPROF owner. The profiler uses Linux x86-64 ucontext, binutils and the existing AVX-512 prerequisites. Raw instruction offsets depend on compiler and link layout.

    gcc -O2 -shared -fPIC ascii_sample.c -o ascii_sample.so
    python3 ascii_sample.py > ascii_ips.csv
    objdump -d -Mintel --disassemble=long_ascii _common*.so
    python3 build_ascii.py "$V5"
    PYTHONMALLOC=debug python3 -X dev check_ascii.py
    for i in 1 2 3; do python3 profile_ascii.py "$i" > "ascii$i.csv"; done
    python3 report_ascii.py ascii1.csv ascii2.csv ascii3.csv > ascii_summary.csv

Each round times 64 calls. The final 15,984-field block of seed 3 was repeated separately after another profiling job overlapped its first run. The independent PC samples were collected in a separate run. The four diagnostic modes passed the nested program suite and additional escaped, wide, and late-failure cases. The generated module uses mutable global instrumentation and must stay isolated.
