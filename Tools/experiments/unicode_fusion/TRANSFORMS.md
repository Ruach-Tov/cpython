# Nested JSON and HTML transformations

The native builder now supports operations on whole subprograms. JSON quoting wraps the selected text in one pair of quotes. HTML escaping uses the same five substitutions as html.escape with quote=True. Either operation can enclose the other, an entire mixed document or just one field.

```python
import html, json
from common import text, table, value, quoted, escaped_html, render

body = table([(1, "A & B")]) + text("\n") + value({"temperature": 18.5})
document = text('{"message": ') + quoted(body) + text('}')
assert json.loads(render(document, True))["message"] == render(body)
assert render(escaped_html(quoted(body))) == html.escape(
    json.dumps(render(body), ensure_ascii=False))
assert render(quoted(escaped_html(body))) == json.dumps(
    html.escape(render(body)), ensure_ascii=False)
```

Native C producers can delimit existing appends with FUSION_BEGIN_JSON or FUSION_BEGIN_HTML and FUSION_END. Each marker follows the same status contract as fusion_append. The fast positional adapter accepts q, a and e respectively without consuming input operands. For example, native(True, b'qshje', fields, rows, obj) produces UTF-8 JSON string content including its quotes, with the slice, HTML and JSON producers all inside that string.

## Implementation

A filter path starts at 1. Appending a zero bit opens JSON, a one bit opens HTML, and shifting right closes the current operation. The emitter processes special ASCII characters from the innermost operation outward. JSON delimiters go through the surrounding path only. Short substitutions are cached by input byte and active path. Expansions exceeding 32 bytes are streamed recursively in pieces. SIMD finds ordinary runs and handles homogeneous pairs and supplementary Unicode blocks. Non-ASCII scalars pass unchanged through these two transforms and are encoded only at the destination.

A filtered program runs through a shared sizing and emission walker. Both walks see the same operands under the GIL. The first determines output length and character width, the second writes a single final str or bytes object. This trades an additional traversal for avoiding intermediate strings. JSON numeric formatting uses the existing decimal kernels. This walker handles exact built-ins and 64-bit integer magnitudes. It does not use every v5 specialization. Programs without filters retain the original planner.

The native path supports eight explicit layers and inherits the JSON depth limit. Unsupported cases return None to request whole-program fallback. common.render performs that fallback with Python operations. It preserves strict UTF-8 exceptions for lone surrogates. Native clients must perform their own fallback. Unbalanced markers raise ValueError on the supported path. No lazy str escapes, and there is no public ABI change.

## Paired CPU time and memory

Every comparison starts with the existing native builder for the inner document. The **standard** control materializes that inner str, then uses CPython's json.encoder.encode_basestring or html.escape for each layer and finally encodes bytes when requested. The **v5** control also materializes the inner str, then calls the earlier native JSON_VALUE path directly for the final destination. This second comparison applies to single JSON quoting. The controls differ in the outer stage. Neither measures an unmodified application from end to end.

| Fixture | Speedup over standard | Speedup over v5 (range) | v5 → fused peak, bytes |
|---|---:|---:|---:|
| Tiny page → str | 1.09× | 0.98× (0.84–0.99) | 492 → 377 |
| Tiny page → UTF-8 | 1.11× | 0.99× (0.64–1.10) | 484 → 369 |
| Medium page → str | 2.57× | 3.23× (3.09–4.42) | 9,143,704 → 4,608,020 |
| Medium page → UTF-8 | 5.61× | 1.81× (1.66–1.96) | 5,701,890 → 1,166,206 |
| Large page → str | 2.42× | 3.17× (3.14–3.88) | 38,198,432 → 19,275,384 |
| Large page → UTF-8 | 9.32× | 2.58× (2.49–2.98) | 23,822,104 → 4,899,056 |
| One final emoji → str | 2.04× | 1.34× (1.24–1.37) | 8,184,064 → 4,100,136 |
| One final emoji → UTF-8 | 19.80× | 3.52× (2.69–4.07) | 5,115,103 → 1,031,175 |
| Dense emoji → str | 8.26× | 3.94× (3.39–4.52) | 1,024,248 → 520,228 |
| Dense emoji → UTF-8 | 9.65× | 2.63× (2.52–3.27) | 1,024,215 → 520,195 |
| ASCII → str | 12.76× | 0.73× (0.67–0.80) | 2,080,132 → 1,031,171 |
| ASCII → UTF-8 | 12.42× | 0.59× (0.58–0.61) | 2,080,124 → 1,031,163 |
| Dense newlines → str | 18.96× | 1.17× (0.83–1.42) | 819,924 → 526,539 |
| Dense newlines → UTF-8 | 16.38× | 0.78× (0.65–0.89) | 819,916 → 526,531 |
| HTML table → str | 2.06× | 1.23× (0.87–1.35) | 122,996 → 58,998 |
| HTML table → UTF-8 | 2.04× | 1.03× (0.65–1.19) | 122,996 → 58,990 |
| JSON records → str | 1.01× | 1.36× (1.18–1.42) | 276,840 → 148,482 |
| JSON records → UTF-8 | 1.70× | 1.82× (1.37–1.98) | 204,663 → 76,305 |

For two layers the staged standard control is the comparison. In UTF-8, applying HTML escaping then JSON quoting reached 15.20× and the reverse order reached 17.21×. Traced peaks fell from 13,133,712 to 1,130,030 bytes and from 13,205,808 to 1,130,040 bytes respectively. These workloads join 999 ASCII fields of 1024 characters, a final emoji and a 1000-row HTML table. Double JSON quoting on the fields alone reached 34.96× (27.73–37.13×) and reduced traced peak by 87.4%. The one-emoji case deliberately exposes whole-string widening. Uniform ASCII uses less traced heap with fusion but regresses against the optimized v5 path. Dense newline UTF-8 also regresses against v5. Timing differences on tiny inputs are noisy.

The medium mixed document combines those fields and table with 1000 JSON records and punctuation. The large case scales their counts by four, eight and four respectively. Three processes ran eleven paired randomized rounds per case with separate calibration, pinned to one allowed CPU on a shared Linux x86-64 host. The summary is the median of the three within-process median CPU-time ratios and the range of those three medians. Individual pairs vary more. These ranges are not confidence intervals. Each method also has a separate tracemalloc peak measurement per process. Prepared inputs and opcode patterns are outside the measurement. Raw CSV stock denotes the standard staged control.

The reported peak is Python-traced heap, excluding C stack, allocator overhead outside tracemalloc and process RSS. GCC 14.2 with -O3 -fstack-usage reported a 9728-byte fusion_build frame (including the inlined filter state), plus 128 bytes per filtered_json frame and 240 bytes per expand_char frame on this build. Those sizes can change with compiler and flags. Tiny heap deltas should not be interpreted as total memory savings. Energy and bandwidth were not measured.

## Reproduction and checks

Use the same v5 build directory, CPython 3.12.16 GIL build and AVX-512 prerequisites as [the common builder](COMMON.md). Use only a disposable scratch build. There is no runtime CPU dispatch.

    bash build.sh
    bash common.sh "$V5"
    for t in test_transform.py test_common.py test_native.py; do
        PYTHONMALLOC=debug python3 -X dev "$t"
    done
    for i in 1 2 3; do
        PYTHONHASHSEED=$i python3 bench_transform.py "$i" > "filter$i.csv"
    done
    python3 compare_transform.py filter1.csv filter2.csv filter3.csv > nested_summary.csv

The 3652 nested checks compare the tuple and native adapters with an independent eager reconstruction. They exercise both ABI readers, filter order, empty groups, randomized records, repeated patterns, full ASCII and Latin-1, deep expansion, surrogates and block boundaries. There are separate malformed-input, depth, cycle and large-integer fallback checks. All three test suites also passed the [sanitizer procedure](COMMON.md) for the builder and included code. The existing linked v5 objects and interpreter were uninstrumented. Leak detection was disabled.
