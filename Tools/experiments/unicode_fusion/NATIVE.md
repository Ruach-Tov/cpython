# Native producer appends

[builder.h](builder.h) gives separately compiled C producers a private, synchronous append interface. [producers.c](producers.c) has two callers. The page producer calls a heading producer and a body producer against the same builder. The generic adapter accepts an operation string and ordinary positional arguments through METH_FASTCALL. Neither caller allocates Python descriptor tuples. The old descriptor entry point uses the same builder and remains available.

```python
from _common import native, page
fields = ["[ok]"]
rows = [(0, "Heath & Quill 0")]
doc = {"x": 1}
a = page(False, fields, rows, doc)
b = native(False, b"tsthtj", "A:", fields, "\n", rows, "\n", doc)
assert a == b == 'A:ok\n<table><tr><td>0</td><td>Heath &amp; Quill 0</td></tr></table>\n{"x": 1}'
assert page(True, fields, rows, doc) == a.encode()
```

The first argument selects UTF-8 bytes when true and ordinary str otherwise. Operations are t (exact text), s (slice each field with [1:-1]), h (escaped table), and j (v5 JSON with ensure_ascii=False). The example is concatenation of independently formatted fragments. Producers must handle escaping for the context in which the result will be used.

## Lifetime and error contract

- fusion_build owns eight inline instruction slots and doubles capacity when needed. A slot is counted only after its operand is owned. The stack builder must never escape the callback.
- Producers pass borrowed references. The builder takes strong references and snapshots exact lists of fields and rows as tuples. JSON objects are read at finish, so edits before sizing are observable. Static literals must remain valid for the entire call and contain only ASCII. No Python strings are needed for the fixed punctuation in the C page producer.
- Callbacks propagate 1 for success, 0 for unsupported input or -1 for a Python exception. Success returns one completed result. A declined operation abandons the whole program and returns None. Unlike common.render, the low-level entry points have no automatic Python retry. For example, strict UTF-8 with a lone surrogate must fall back to eager encoding to produce the correct exception. An invalid operation byte raises ValueError.
- All potentially GC-tracked snapshots precede JSON sizing. Retain the GIL throughout and permit no callbacks during JSON planning or replay. Cleanup releases every committed operand, spill storage and per-operation planning state on both success and failure. Two immutable JSON separators live in module state and are reused across calls. As in v5 this is a private experimental extension for the GIL build.
- The callback API, opcode layout and entry points are internal experiments. No public CPython object layout changed. Existing direct and Limited API clients read ordinary completed strings.

## Paired CPU measurements

The comparison baseline is the original specialized assembly extension and JSON v5 followed by a join. The small ASCII page uses the example above. The wide control contains a cat emoji, a table with quotes and an ampersand, and a JSON value with an accented letter. The medium and large fixtures are defined in [COMMON.md](COMMON.md).

| Document | Fresh descriptors | Generic native | C page producer (range) | Specialized → C page peak bytes |
|---|---:|---:|---:|---:|
| Small str | 0.66× | 1.31× | 1.67× (1.09–1.80) | 568 → 213 |
| Small UTF-8 | 0.67× | 1.36× | 1.65× (1.33–1.77) | 480 → 205 |
| Small wide str | 0.69× | 1.50× | 1.74× (1.67–2.41) | 964 → 484 |
| Small wide UTF-8 | 0.60× | 1.52× | 1.62× (1.51–1.75) | 504 → 217 |
| Empty fields str | 0.35× | 0.82× | 1.32× (0.98–1.42) | 326 → 62 |
| Empty fields UTF-8 | 0.46× | 1.35× | 1.69× (1.65–1.93) | 289 → 54 |
| Medium str | 1.34× | 1.90× | 1.83× (1.45–2.17) | 8,823,182 → 4,648,228 |
| Medium UTF-8 | 1.01× | 1.21× | 1.19× (1.14–1.21) | 2,280,138 → 1,236,426 |
| Large str | 1.74× | 1.98× | 1.89× (1.44–2.13) | 36,306,630 → 19,692,744 |
| Large UTF-8 | 1.19× | 1.16× | 1.22× (1.12–1.37) | 9,525,838 → 5,436,428 |

For the small ASCII document, directly pairing the fresh descriptor and C page times by round gives 2.78× for str and 2.45× for UTF-8. The equivalent large ratios are both about 1.00×. Those ratios compare the two complete paths, including differences in calls and punctuation handling. They cannot be inferred by dividing medians. On large inputs the gain over specialized producers comes primarily from avoiding intermediate outputs.

Standalone controls still favor specialized entry points in several cases. The generic adapter gave 0.88× for JSON records to str and 0.89× for a singleton JSON object to bytes. Empty fields to str reached 0.82× with generic dispatch. The separately compiled C page producer won at the median in all ten document/destination pairs. This does not establish a universal win.

## Reproduction

Use the [common build instructions](COMMON.md) including the original assembly baseline and the v5 scratch build, CPython 3.12.16, Linux x86-64 and the required AVX-512 features. The only new build dependency is producers.c, included by common.sh. Do not install this extension.

    bash common.sh "$V5"
    PYTHONMALLOC=debug python3 -X dev test_native.py
    PYTHONMALLOC=debug python3 -X dev test_common.py
    for i in 1 2 3; do
        PYTHONHASHSEED=$i python3 bench_native.py "$V5" "$i" > "native$i.csv"
    done
    python3 compare.py native1.csv native2.csv native3.csv > native_summary.csv

Each run has 11 randomized paired rounds per case on one allowed CPU. Each method calibrates its own batch length to target about 9 ms. The table summarizes the median and observed range of three process medians. These are descriptive ranges on a shared system, not confidence intervals. Peak tracemalloc bytes come from separate calls, excluding prebuilt inputs, module setup, native stack storage and process RSS. The CSV label stock denotes specialized kernels, reuse denotes prebuilt Python descriptors, build creates descriptors on every call, native uses the operation bytes and page calls the C producers. The previous common harness used different wrappers and calibration. Compare variants within this run.

Both test suites also passed with SANITIZE=1 following COMMON.md, using AddressSanitizer and UndefinedBehaviorSanitizer on common.c, its includes and producers.c. Linked v5 objects and the interpreter were uninstrumented. Leak detection was disabled. Tests cover 1000 additional mixed pages, client reads, through 513 instructions, invalid operations after buffer growth, late cyclic input and invalid rows after planning, and repeated reference-count checks. Allocator failure was not injected.
