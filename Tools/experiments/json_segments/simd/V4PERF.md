# json-simd-v4 regression check

Tested tag [json-simd-v4](https://github.com/Ruach-Tov/cpython/tree/json-simd-v4) at 39ca6847a82506f1025764bdf0912a874a8668e3. This tests the JSON compatibility extensions on a shared AMD EPYC 9V74 guest with GIL CPython 3.12.16, GCC 14.2 and pyperf 2.11.0. It covers the pyperformance json_dumps benchmark and explicit supplemental paths. It does not measure the entire pyperformance suite or a rebuilt interpreter.

## Results

[Complete summary](v4-summary.csv). Ratios above one favor v4. Brackets give 95% bootstrap intervals. The last column uses the separate within-process wall-time check.

| Official workload | pyperf vs stock | pyperf vs fork | pyperf vs v3 | Within process vs v3 |
|---|---:|---:|---:|---:|
| ALL | 1.51 [1.24, 1.83] | 1.69 [1.08, 2.04] | 1.24 [0.99, 1.35] | 0.89 [0.85, 0.94] |
| EMPTY | 1.23 [0.79, 1.42] | 1.00 [0.93, 1.59] | 0.97 [0.92, 1.24] | 1.00 [0.92, 1.15] |
| SIMPLE | 1.29 [0.89, 1.78] | 1.15 [0.83, 1.57] | 1.10 [0.52, 1.23] | 0.97 [0.88, 1.22] |
| NESTED | 1.69 [1.05, 1.86] | 1.55 [1.27, 1.83] | 1.03 [0.81, 1.36] | 0.87 [0.78, 1.00] |
| HUGE | 1.83 [1.47, 2.12] | 1.87 [1.67, 2.43] | 0.81 [0.52, 0.98] | 0.81 [0.75, 0.86] |

The aggregate beats both baselines in both designs. The within-process aggregate measured 1.30× vs stock and 1.35× vs fork. V3 vs v4 aggregate estimates disagree across designs, and NESTED shows a possible regression within process. EMPTY has no confirmed regression. The benchmark is too noisy to rule out a few percent.

**HUGE regressed against v3.** [Independent pyperf replication](v4-huge-summary.csv) using 20 fresh worker pairs, 12 loops per value, five values per worker, two warmups and balanced order on both CPUs measured 0.802× [0.700, 0.884]. That is about 25% longer per invocation. [Raw values](v4-huge.csv). The official function never calls the new byte or descriptor methods. In these binaries nm -S shows nested_plan at offset 0x12b80 with size 0xeaf in realize.so and offset 0x13b90 with size 0x450 in firstvec.so. Generated code and placement both changed. A controlled build separating the new sinks into another compilation unit could test whether inlining or other compiler decisions contribute.

### Supplemental wall-time ratios

| Workload | vs stock | vs fork | vs v3 |
|---|---:|---:|---:|
| Random floats | 12.18 | 11.22 | 0.98 |
| Eighths | 13.09 | 13.19 | 0.99 |
| Bytes inline | 18.12 | 8.45 | 6.49 |
| Bytes mixed | 18.69 | 11.54 | 13.77 |
| Bytes separate field | 23.59 | 17.14 | 19.20 |
| Bytes escaped | 33.50 | 29.98 | 21.49 |
| Socket inline | 10.58 | 7.02 | 6.10 |
| Socket mixed | 9.89 | 8.07 | 7.37 |

V3 float comparisons include one in their intervals. The large byte and socket ratios require selecting a different destination explicitly. They cannot be applied to ordinary string-returning json.dumps.

## Method

Stock uses the installed _json. The fork baseline is new312.so from [MACRO.md](MACRO.md). V3 uses realize.so from [EMIT8.md](EMIT8.md). V4 uses firstvec.so from [SERIAL.md](SERIAL.md). All four invoke the same Python json.dumps for the official cases. The tagged extensions are loaded into json.encoder in the worker. V4 retains the v3 string algorithm and adds explicit bytes and descriptor methods. Compiler layout may differ. Baseline output is checked before timing.

[v4perf.py](v4perf.py) verifies the hash of the original pyperformance script and invokes it via [macro_json.py](macro_json.py). Each of 12 blocks uses CPU 2 or 8 in alternation. Case and encoder order are shuffled. For each case and encoder, one fresh pyperf worker collects two warmups and five values. The fixed outer loop counts are in [v4-macro.csv](v4-macro.csv). Values are ms per invocation of the official function. EMPTY serializes 2,000 empty dictionaries. SIMPLE and NESTED serialize 1,000 dictionaries each. HUGE serializes one list of 1,000 references to the nested dictionary. ALL times the actual combined benchmark.

[v4paired.py](v4paired.py) repeats the official function within one process per CPU, rotating each implementation through all four positions per block. It records wall and thread CPU times for 21 blocks on each CPU. Additional inputs include lists of 4,096 floats, 1 MiB UTF-8 workloads and 8 MiB socket messages. The bytes control uses json.dumps with ensure_ascii=False followed by strict UTF-8 encoding. V4 uses try_utf8. Inline places a cat emoji inside a wide string. Mixed splits the payload evenly between ASCII and a wide string ending in an emoji and adds a 1 KiB ASCII field. Field puts the emoji in a separate small field. Escaped includes a newline and quote every 64 characters and an emoji field.

Socket timings include one randomized send per encoder per block through acknowledgement from a separate pinned AF_UNIX receiver, with a byte-checked warmup per encoder. The first three encoders use the bytes control then sendall. V4 calls try_stream with 4 MiB + 4 KiB scratch. These whole-path comparisons include different APIs and system calls. See [SERIAL.md](SERIAL.md) for equal-capacity controls. The paired data are in [v4-pair2.csv](v4-pair2.csv) and [v4-pair8.csv](v4-pair8.csv).

[v4stats.py](v4stats.py) reports medians of worker or rotation medians and median paired baseline/v4 ratios. Each 95% interval uses 5,000 pooled block bootstrap resamples. Ratios of separate medians may differ. Intervals characterize this run, with no adjustment for multiple comparisons, temporal correlations or machine differences. Intervals spanning one leave the direction uncertain. They do not establish equivalence.

## Reproduction

Follow MACRO.md for the original benchmark and fork baseline and SERIAL.md through firstbuild.py in the same scratch build. Ensure the four extension files and pyperf are importable. Run with assertions enabled and permitted CPU IDs.

    python3 v4perf.py 12 > v4-macro.csv
    python3 v4paired.py 2 7 21 > v4-pair2.csv
    python3 v4paired.py 8 3 21 > v4-pair8.csv
    python3 v4stats.py v4-macro.csv v4-pair?.csv > v4-summary.csv

For the targeted replication, keep the generated worker wrappers from v4perf.py and run

    python3 v4huge.py > v4-huge.csv
    python3 v4huge_stats.py v4-huge.csv > v4-huge-summary.csv
