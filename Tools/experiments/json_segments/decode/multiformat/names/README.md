# Weave XML opening names

The [text experiment](../text/README.md) left 10,631 Python allocator
requests on 256 rows of 40 child fields. The [instrumented parser](counts.csv)
counted 10,497 opening-name resolutions. Of these, 10,455 hit ElementTree's
name cache. Even a hit goes through PyBytes_FromStringAndSize to prepare
the lookup key. Single-byte keys can reuse existing objects.

The [patch](names.patch) shares the attribute matcher with opening tags.
The binding supplies a tuple of exact strings at parser setup, containing
the record selector and, for child queries, the two field selectors.
The parser owns the tuple and compares Expat's expanded UTF-8 names by
length and bytes, accounting for ElementTree's leading namespace brace.
A hit reuses the selector object. A miss sends None to the registered
native target. All events still advance depth, so ignored wrappers cannot
turn descendants into direct children. No Expat pointer is retained.
Surrogates in selectors leave ordinary name resolution enabled.

On the wide child input, 768 starts matched and 9,729 used the sentinel.
No opening name needed the ElementTree cache. Expat still parses every
element and validates the entire document. Unique unused names still
cost substantial memory in the parser. The linear matcher targets the
current one or three selectors. Ordinary ElementTree callers do not
opt in. Use the private parser, native target and binding as a matched set.

## Measurements

[First sweep](summary-31.csv) and [repeat](summary-79.csv) compare
direct matching against the previous selective text path in the same
binary. Ratios above one favor direct matching. Each sweep uses five
pinned CPUs, 16 randomized paired rounds per CPU and two parses per
timing with process CPU time. We report medians of per-CPU median
paired ratios. The CSV low and high columns give the CPU range, not
confidence limits. Raw rounds are in [31](times-31.csv) and [79](times-79.csv).

| Shape | First | Repeat | Prior requests | Direct requests |
| --- | ---: | ---: | ---: | ---: |
| Children 256 × 40 | 1.14× | 1.07× | 10,631 | 88 |
| Children 2,048 × 2 | 1.17× | 1.26× | 6,199 | 49 |
| Attributes 256 × 40 | 1.00× | 0.99× | 625 | 365 |
| Attributes 2,048 × 2 | 1.07× | 1.18× | 4,332 | 2,280 |
| Unique unused names | 1.31× | 1.43× | 30,134 | 9,893 |
| Single-byte unused name | 1.09× | 1.10× | 824 | 50 |

Wide children fell from 396,749 to 15,658 cumulative requested bytes.
The second sweep's CPU range was 0.90–1.22×. Wide attributes showed
no consistent speed change. The two extra controls have 38 empty
unused elements per row, using either unique names or repeated x.

The [unchanged application](program-summary.csv) compares the whole
guarded path with stock ElementTree and the original Python computation
on CPython 3.16. Two workers alternate order for 12 rounds on each
of five CPUs ([raw](program-times.csv)). Wide children measured 1.89×
(1.85–2.64×), with 88 requests vs 32,634 and 15,658 bytes vs 1,882,913.
All memory numbers count Python MEM/OBJ allocation requests during a
warmed call. They do not measure peak memory, RSS or energy consumption.

## Reproduce

Build the preceding text experiment and its prerequisites first.
Set W to the absolute path of the GIL Pipeline interpreter. Run here
with CPUs 1 through 5 available.

```sh
sh build.sh
sh check.sh
DEST=count EXTRA_FLAGS=-DWEAVE_NAME_COUNTS sh build.sh
PYTHONPATH="$PWD/count:$PWD:$PWD/../shared:$PWD/..:$PWD/../.." WEAVE_MODE=indexed "$W" counts.py >counts.csv
sh run.sh
sh application.sh
```

Only the count build includes instrumentation. The 613 [new checks](verify_names.py)
include namespace aliases, embedded NUL selectors, invalid registrations,
ignored nested elements, malformed XML and every byte split of a UTF-8
and UTF-16 example. They passed alongside prior depth, attribute, text,
multiformat and frontend checks normally and with extension ASan/UBSan
(leak detection off). The ordinary ElementTree suites ran 544 tests
with 13 skips and no failures.
