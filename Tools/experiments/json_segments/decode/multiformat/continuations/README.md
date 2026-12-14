# Compiled continuations and JSON projection

An opt-in experiment on top of [decision programs](../decision/README.md)
at 987ec91. No change to default compilation or public JSON APIs.

## Where the XML time went

[Before](before.csv) and [after](after.csv) are single-threaded SIGPROF
samples over eight CPU seconds per mode on CPU 2. The workload has 500
rows, three flags first at 10% probability each, and eight numeric fields.
In conditional mode Expat took 1,447 of 1,996 samples before and 1,386
of 1,926 after. Name lookup took 58 and 8 respectively. Decision evaluation
took 20 and 21. Sampling shares are approximate and include compiler
inlining effects. They do not establish a speedup on their own.

The existing table or decision graph supplies the continuation at row
entry and after each test. XML retains the remaining slot mask, clearing
consumed slots. Flat programs compile 32 candidate masks keyed by low
bits of the first byte. Intersecting a mask with remaining demand and
the element or attribute selection precedes full name comparison.
Nested paths and expanded names retain the general traversal.
The new program fields for dispatch and zero proofs total 224 bytes
before alignment. The two-byte arithmetic instruction format is unchanged.

[Seed 31](summary-31.csv) and [seed 79](summary-79.csv) compare
persistent processes running the parent and candidate. Each ratio is
reference CPU time divided by candidate CPU time. We randomized the
order of four modes within each round, timing two calls per mode.
All timing experiments here report the median of five per-CPU medians
over 16 paired rounds on CPUs 1–5. Ranges are observed CPU medians,
not confidence intervals. This is one shared Linux x86-64 machine.

| Flag position | Probability | Parent conditional / new conditional, seed 31 | Seed 79 |
|---|---:|---:|---:|
| First | 10% | 1.050 | 1.065 |
| First | 50% | 1.216 | 1.139 |
| First | 100% | 1.253 | 1.089 |
| Last | 10% | 1.090 | 0.967 |
| Last | 50% | 1.045 | 1.021 |
| Last | 100% | 0.878 | 1.010 |

The earlier conditional slowdown was not consistent. Late flags still
matter. With 50% flags last, new conditional versus new eager scored
0.846 and 0.922. Keep both modes available. A useful next experiment
would choose withdrawal based on how many payload slots remain at
the first predicate. Raw [31](times-31.csv) and [79](times-79.csv).

## Numeric properties

For each arithmetic expression compile a mask of inputs whose individual
zero value proves the result zero. A load contributes one bit. Multiply
takes the union, addition and subtraction take the intersection. Check
required inputs first, so missing or unsupported values still cause replay.
The simple product specialization retains its direct multiply.

[Numeric measurements](numeric.csv) compare the parent and candidate
on 500 JSON rows computing sums of a*b*c and a+b, one call per timing.
With (2,3,4) the ratio was 0.983 (0.918–1.003), with (2,3,0) 1.062
(0.917–1.557), and with (10**12,10**12,0) 19.437 (17.166–22.401).
Only the last case avoids a full Python replay after intermediate
overflow. It deliberately exercises this boundary. Typical arithmetic
has no clear win here.

## From input text to output text

[Ordinary function](project.py) and [frontend](pipeline.py)

```python
from pathlib import Path
from pipeline import compile_source

run = compile_source(Path('project.py').read_text())
doc = '[{"name":"Ada","price":7,"qty":3,"active":true}]'
assert run(doc) == '[{"name": "Ada", "total": 21}]'
```

The opt-in loader executes trusted source with json in scope. The
recognized form is one function returning default json.dumps of one
list comprehension over default json.loads. Each result is a dictionary
with two distinct constant string keys in order, one direct string
field and one integer expression over direct fields using +, - and *.
Filters may combine direct field tests with and, or and not. Keys and
variable names are arbitrary. Unrecognized bodies run normally.
Use the standard unmodified JSON module. Instrumentation, mutable
library internals and arbitrary module loading are outside this prototype.

The scanner validates the input and keeps the last text token's bounds
until row completion. Selected canonical ASCII tokens copy directly.
Other selected strings are decoded and escaped by the segmented writer.
Per-row integer results write directly to the private output. The result
is published only after a successful decode. Unsupported values and
overflow replay the ordinary function. This still allocates the output
and some temporary strings. It avoids building both complete lists.

[Paired timings](pipeline.csv) compare the ordinary function against its
compiled wrapper on the same GIL CPython 3.16 build and experimental
_json extension. Each call includes decoding, filtering, computing
and dumping 500 rows. Compilation and input creation are excluded.
Peak bytes are separate single-call tracemalloc readings, excluding
input and plan. They do not measure RSS or energy.

| Fields | Selected | Name | Speedup | CPU range | Ordinary peak B | Compiled peak B |
|---:|---:|---|---:|---:|---:|---:|
| 4 | 10% | ASCII | 2.14 | 2.06–3.40 | 120516 | 7896 |
| 4 | 10% | Escaped | 2.57 | 2.45–2.62 | 138686 | 8745 |
| 4 | 100% | ASCII | 3.37 | 3.26–5.30 | 218516 | 25583 |
| 4 | 100% | Escaped | 1.95 | 1.71–2.16 | 236686 | 31565 |
| 40 | 10% | ASCII | 4.06 | 3.63–5.88 | 1387342 | 10418 |
| 40 | 10% | Escaped | 4.52 | 3.56–5.58 | 1405512 | 11267 |
| 40 | 100% | ASCII | 3.58 | 3.49–4.11 | 1480270 | 28105 |
| 40 | 100% | Escaped | 2.61 | 2.35–3.85 | 1498440 | 34087 |

All timed documents hit the native path. Replay can cost an extra scan.

## Reproduction and validation

Build the parent decision experiment and its dependencies first. Export W
as the absolute path to the GIL Pipeline interpreter. Use a separate
system python3 for the reference generator (tested with CPython 3.12.16).

```sh
sh build.sh
sh check.sh
DEST=../decision/opt sh profile.sh before
sh profile.sh after
sh xml.sh
. ./env.sh
"$W" -P numeric.py >numeric.csv
"$W" -P bench_pipeline.py >pipeline.csv
```

The [isolated oracle](oracle.py) and same-build reference agreed with
the wrapper on 3,000 generated documents including exceptions. 1,789
ran natively. [Tests](verify.py) include another 2,700 arithmetic cases,
duplicate keys, malformed data, large strings and guard failures.
The custom checks passed in optimized and ASan/UBSan extension builds
with leak detection disabled. The JSON, CSV and ElementTree unittest
suites ran 959 tests with 18 skips. This is single-host validation.
Independent replication on other builds and hardware remains open.
