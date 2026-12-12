# Realizing the JSON plan directly into UTF-8

This GIL-only CPython 3.12.16 experiment adds an explicit bytes destination to the [v3 encoder](EMIT8.md). It implements the output of json.dumps(x, ensure_ascii=False).encode("utf-8") with default separators and strict UTF-8. Python str, json.dumps and the socket API are unchanged. A final bytes object is still allocated and passed to sendall. There is no kernel zero-copy or streaming claim.

## What changed

[utf8build.py](utf8build.py) derives a sibling of the recursive planner from realize.c with a new string sizing and emission path. Its numeric instructions, including SIMD binary64, and 16-bit plan format are unchanged. try_utf8 returns bytes for supported exact types or None to delegate to the ordinary encoder. The Python wrapper in [utf8check.py](utf8check.py) handles fallback, including strict surrogate failures, unsupported types and cycles. No custom encoder options are accepted.

ASCII leaves reuse the existing mask plan, escape replay and direct copies. [utf8leaf.h](utf8leaf.h) handles non-ASCII leaves in 16-code-point groups. Ordinary ASCII runs in a wide source narrow directly into the destination. Other blocks without JSON escapes pack one UTF-8 spelling per lane and compress away zero padding. NUL always takes the escape path. Escaped blocks and tails use scalar code. The first pass counts exact bytes and declines surrogates. The second writes into a single final bytes allocation. Plan storage and small auxiliary allocations remain.

## Measurements

Stock is the installed CPython _json. V3 uses realize.so at 5fdc124, with the same Python dumps and encode calls. Direct uses the explicit wrapper. All measured inputs took the direct path. These whole-path ratios include differences in API overhead and in the vector kernels. They cannot isolate the contribution of omitting the intermediate Unicode string alone.

| ASCII payload and one emoji | Bytes vs v3 | Bytes vs stock | Socket vs v3 (95% interval) | Socket vs stock |
|---|---:|---:|---:|---:|
| 64 KiB, inline | 6.09× | 11.05× | 1.83× [1.60, 2.04] | 2.57× |
| 64 KiB, separate field | 24.21× | 34.01× | 2.59× [2.07, 3.82] | 2.58× |
| 1 MiB, inline | 6.33× | 13.80× | 2.78× [1.88, 3.98] | 5.04× |
| 1 MiB, separate field | 17.83× | 24.06× | 3.75× [2.53, 6.07] | 4.72× |

With an inline emoji the Python source is already wide. In a separate field the ASCII source remains narrow, so direct can copy it without widening. V3 produces a four-byte-wide document in both cases. At 64 KiB the inline emoji at the beginning, middle or end gave 6.04×, 6.09× or 6.08× respectively. A separate control reusing a constructed v3 C encoder still showed 9.60× inline and 30.86× separate at 64 KiB. Absolute ratios varied across runs.

For 1,024 records with numeric fields and one emoji in one record, direct achieved a 1.84× speedup for bytes and 1.57× [1.31, 2.00] through the socket vs v3. For 1 KiB payloads scheduling dominated. The ASCII-only socket control measured 0.84× [0.67, 1.11] there. At 1 MiB the ASCII-only socket result was 1.00× [0.82, 1.31]. No reliable improvement on those controls.

Peak traced bytes for 1 MiB inline fell from 8,388,797 to 1,048,710. Separate-field peaks fell from 8,388,885 to 1,083,545. These are medians of three independent encoding measurements, excluding prebuilt inputs, stack, receiver and kernel memory. The socket rows repeat encoding-only peak measurements. The extra plan memory for the narrow input is visible. No energy measurements.

## Method and reproduction

Follow EMIT8.md through emitbuild.py on a compatible Linux AVX-512 system, including VBMI2 and the earlier ISA requirements. In the scratch build run the following with permitted sender and receiver CPU IDs.

    python3 utf8build.py
    PYTHONMALLOC=debug python3 utf8check.py
    bash utf8san.sh
    python3 utf8control.py 2 > utf8control2.csv
    python3 utf8bench.py 2 7 21 > utf8-2.csv
    python3 utf8bench.py 8 3 21 > utf8-8.csv
    python3 utf8control.py 8 > utf8control8.csv
    python3 utf8stats.py utf8-?.csv > utf8-summary.csv
    python3 utf8controlstats.py utf8control?.csv > utf8-control.csv

Shared AMD EPYC 9V74 guest. Inputs were constructed before timing. Each block rotates three implementations through every position with shuffled starting order. Use median ns per call in each block. [Summary](utf8-summary.csv) reports marginal median microseconds and paired median speedups with 95% percentile intervals from 3,000 block resamples. Ratios of separate marginal medians can differ. The [C API control](utf8-control.csv) uses four batches per implementation per block and omits bare strings. Intervals cover local variation only.

The socket measurement starts before serialization and stops when a separate process acknowledges receipt of every byte over an AF_UNIX stream socketpair. The receiver checks one full message per implementation before timing, then drains fixed-length messages into a reusable buffer. This includes scheduling, copying, sendall, receive and a one-byte acknowledgement. It does not model TCP, TLS or a remote network.

All 2,890 direct comparisons and 46 fallback checks passed with the debug allocator and ASan/UBSan, including every Unicode scalar value, boundary lengths, control characters, nonfinite numbers and nested records. The sanitizer build instruments the extension and decimal emitter. The host and regpack.o remain uninstrumented. Leak detection is disabled.
