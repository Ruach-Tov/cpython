# Direct XML structural events for Weave

This opt-in experiment extends the [opening name path](../names/README.md).
Expat still parses and validates the whole document. A private versioned
[event interface](event_sink.h) lets ElementTree deliver starts and ends
directly to the exact native Weave target. The [patch](events.patch)
keeps the preceding text interface and ordinary parser behavior available.

The native target owns the three selector strings. At registration it caches
UTF-8 views into them. Expat pointers are consumed only during the callback.
The target classifies names according to depth, comparing expanded names
only for possible roles. Bit 4 identifies a record, bits 1 and 2 select the
left and right operands. Equal selectors set both operand bits. Once a
child supplies a value, later siblings cannot replace it. Unwanted
elements still change depth. An end event completes the field or row.

For attribute queries the target reads Expat's normalized values on matching
rows, stops searching when both operands are known and parses supported
decimals directly. Unsupported numbers, mixed content or overflow can
still force replay through the existing Python fallback after validation.
Surrogate selectors decline registration. This is a private matched build
for the supported reduction on complete, rewindable documents.

## What changed

[Instrumented counts](counts.csv) on 256 rows of 40 child fields show
10,497 starts and 10,497 ends. Direct delivery eliminates 20,994 Python
protocol calls and 10,497 PyDict_New calls for event arguments. Both
variants in the same binary make 88 Python allocator requests. Reusing
empty dictionaries can hide extensive work from allocator instrumentation.
The new parser and target together add 56 requested bytes per call
compared with the preceding build on this host.

| Input | First speedup over prior | Repeat | Prior requests | Direct requests |
| --- | ---: | ---: | ---: | ---: |
| 2,048 × 2 attributes | 1.60× | 1.76× | 2,280 | 46 |
| 2,048 × 2 children | 1.39× | 1.36× | 49 | 49 |
| 256 × 40 attributes | 1.02× | 1.07× | 365 | 86 |
| 256 × 40 children | 1.57× | 1.50× | 88 | 88 |
| Unique unused names | 1.20× | 1.28× | 9,893 | 9,893 |
| Single-byte unused names | 1.65× | 1.76× | 50 | 50 |

[First sweep](summary-31.csv) and [repeat](summary-79.csv) use the same
extensions with event delivery switched at setup. Each sweep has 16
randomized paired rounds per pinned CPU, two parses per process CPU
timing. Raw samples are in [31](times-31.csv) and [79](times-79.csv).
The wide attribute result is small and the first CPU range crosses 1.
The comparison includes depth-aware matching and native attribute
conversion as well as dispatch changes.

## Unchanged applications

[Application measurements](program-summary.csv) include the whole guarded
frontend against ordinary Python with stock ElementTree on CPython 3.16.
Two persistent workers alternate first position for 12 paired rounds per
CPU ([raw](program-times.csv)). Both protocols report the median of five
per-CPU median paired ratios. Ranges are CPU extrema, not confidence limits.

| Input | Speedup | CPU range | Stock → Weave requested bytes |
| --- | ---: | ---: | ---: |
| 2,048 × 2 attributes | 2.87× | 2.49–3.11× | 1,122,558 → 11,138 |
| 2,048 × 2 children | 2.35× | 2.05–2.97× | 1,055,134 → 11,034 |
| 256 × 40 attributes | 2.24× | 1.97–3.74× | 1,242,414 → 15,186 |
| 256 × 40 children | 2.84× | 2.32–3.72× | 1,882,913 → 15,714 |

Memory counts cover cumulative Python MEM/OBJ requests in warmed calls.
Peak RSS and energy were not measured.

## Reproduction

Build the preceding names experiment and its prerequisites first. Set W
to the absolute GIL Pipeline interpreter path. Use CPUs 1 through 5.

```sh
sh build.sh
sh check.sh
DEST=count EXTRA_FLAGS=-DWEAVE_EVENT_COUNTS sh build.sh
PYTHONPATH="$PWD/count:$PWD:$PWD/../shared:$PWD/..:$PWD/../.." WEAVE_MODE=indexed "$W" counts.py >counts.csv
sh run.sh
sh application.sh
```

Only the count build has counters. The [962 new checks](verify_events.py)
cover both operand roles, duplicate fields, namespace aliases, event
queues, every byte split of UTF-8 and UTF-16 samples, fallback and error
ordering. These and prior depth, attribute, text, name, multiformat and
frontend checks passed normally and under extension ASan/UBSan with leak
detection disabled. The standard ElementTree suites ran 544 tests with
13 skips and no failures.
