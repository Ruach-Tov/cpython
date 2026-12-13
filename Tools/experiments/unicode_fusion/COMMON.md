# Composing producer plans

The private builder in common.c uses a 16-bit opcode per batch with separate operands and state. The instruction record includes pointers and a length, so its total size exceeds two bytes. TEXT, SLICES, TABLE and JSON_VALUE append to the same destination. Sizing can specialize a slice batch to ASCII, fixed four-byte UTF-8 or dense mixed UTF-8. JSON keeps v5's 16-bit leaf tape, numeric kernels and escape metadata. One branch per producer batch avoids a dispatch per character or HTML field.

```python
from common import text, slices, table, value, render
heading = text("Report ") + slices(["[猫]", "[🐈]"])
body = table([(1, "A & B")]) + text("\n") + value({"reading": 0.125})
program = heading + text("\n") + body
assert render(program, True) == render(program).encode()
```

This composes adjacent output, not arbitrary nested transformations. A table is a fixed escaped HTML table. Slices remove the first and last character of each field. JSON uses default separators with ensure_ascii=False. The example produces a sequence of text fragments, not a single JSON document. Escaping an entire inner plan as a JSON string would require a further operation.

The Python tuple descriptors hold strong references to inputs and can be reused. Concatenating descriptors copies references. Each invocation recompiles the native instructions, sizes once across the program and replays into one final str or bytes allocation. Lists of rows or slices are snapshotted before the JSON walks. Mutable JSON values are read at render time. No plan survives between those walks except synchronous C state. As in v5, keep the GIL and avoid callbacks or tracked allocations during these walks. The first JSON state, eight instructions and one small HTML batch have inline storage. Traced heap peaks exclude that stack space. Multiple JSON instructions require additional state. Unsupported input returns None from compose and render retries the complete program eagerly. Standalone specialized paths remain available.

## Reproduce

Use the exact Linux x86-64 AVX-512 CPU and GIL CPython 3.12.16 prerequisites in [v5](../json_segments/simd/README.md). There is no CPU dispatch. Build v5 in a separate scratch directory, including split.so, splitsinks.c, splitcore.o, emit8.o and regpack.o. Set V5 to its absolute path. Work in a scratch copy of this directory. Never install these experimental extensions. Set REPO to the repository root.

    bash build.sh
    bash common.sh "$V5"
    PYTHONMALLOC=debug python3 -X dev test_common.py
    python3 test_assembly.py

To compare with the original specialized binary, rebuild the assembly module from the preceding source after running the tests. The checked-in refactor extracts the same row and slice kernels into runs.h for reuse.

    git -C "$REPO" show 029cc29170aa1eb45bce0e64e9b97ff2b40f966c:Tools/experiments/unicode_fusion/assembly.c > baseline.c
    cc -O3 -Wall -shared -fPIC $(python3-config --includes) baseline.c -o "_assembly$(python3-config --extension-suffix)"
    for seed in 1 2 3; do
        PYTHONHASHSEED=$seed python3 bench_common.py "$V5" "$seed" > "common$seed.csv"
    done
    python3 compare.py common1.csv common2.csv common3.csv > common_summary.csv

For sanitizer coverage of common.c and its includes, rebuild and run separately. The linked v5 objects and interpreter are uninstrumented.

    SANITIZE=1 bash common.sh "$V5"
    ASAN_OPTIONS=detect_leaks=0 LD_PRELOAD=$(gcc -print-file-name=libasan.so) PYTHONMALLOC=malloc python3 test_common.py

## Interpretation

The raw CSV label stock means the **specialized** implementations here, including a reused v5 encoder for str and v5 try_utf8 for bytes. The composed baseline joins already-realized fragments using the requested output type. Common measures reusable Python descriptors with native sizing and emission included. Build also constructs the Python descriptors on every call. Neither measure caches serialized data. The high-level render wrapper and unsupported-input fallback are outside the timed paths. Expected output comes from independent Python reference operations.

Three processes each ran eleven randomized paired rounds on one allowed CPU. The summary shows the median of the process median CPU-time ratios, their range, the equivalent wall ratio and median traced peak bytes from separate calls. Ratios above one favor composition. These ranges do not establish statistical equivalence. The host was noisy and individual pairs vary. The mixed document contains a label, a slice batch, two newlines, an HTML table and a JSON value. The medium case uses 999 KiB of ASCII followed by an emoji, 1000 table rows and 1000 JSON records. The large case repeats those inputs 4, 8 and 4 times respectively.

## Findings

| Document and destination | Reused descriptors | Construct each call (range) | Specialized → construct peak, bytes |
|---|---:|---:|---:|
| Small str | 1.27× | 0.72× (0.68–0.75) | 568 → 995 |
| Small UTF-8 | 1.09× | 0.63× (0.52–0.77) | 480 → 987 |
| Medium str | 1.57× | 1.54× (1.53–1.73) | 8823182 → 4649106 |
| Medium UTF-8 | 1.06× | 1.09× (1.04–1.14) | 2280138 → 1237304 |
| Large str | 1.61× | 1.75× (1.41–1.77) | 36306630 → 19693622 |
| Large UTF-8 | 1.36× | 1.27× (1.19–1.32) | 9525838 → 5437306 |

Building descriptors adds work. Apparent advantages of building over reusing on some large inputs should be treated as timing variation. For tiny documents the construction penalty is consistent. Current tuple concatenation is convenient for short programs, but repeated left-associated concatenation would copy quadratically many references for long ones.

Across 20 standalone producer/destination combinations, the unweighted median of speedup ratios was 0.955× with reusable descriptors and 0.966× with construction included. These are descriptive summaries, not throughput predictions. Reused JSON records reached 1.028× for str and 0.988× for UTF-8. The weakest reused case was mixed dense slices to str at 0.739×, while short ASCII slices reached 1.767×. The shared builder does not uniformly match dedicated kernels. The strongest reason to use it is elimination of intermediate results at composition boundaries.

The mixed tests include 2000 randomized compositions plus boundary widths, repeated references, escapes, numeric runs, mutation between renders, cyclic fallback, strict encoding errors, ABI readers, reference counts and supplementary SIMD block tails. The debug allocator and ASan/UBSan runs passed within the instrumentation scope above. The experiment preserves ordinary output types. It provides no new public ABI.
