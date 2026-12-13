# Weave input experiment 3 — JSON record projection

This opt-in extension builds on [hybrid key recognition](../keys/README.md).
A caller declares the fields needed by a consumer before decoding a str.

```python
from projection import compile_projection

decode = compile_projection(("price", "quantity"))
total = sum(row["price"] * row["quantity"] for row in decode(document))
```

The decoder selects keys from a root object or each object directly in
a root array. It preserves all selected subtrees and non-record elements.
Absent fields stay absent. Duplicate selected keys retain their original
position and last value. Empty selection produces empty records. The
caller is responsible for choosing a sufficient set. Ordinary json.loads
still produces the full graph. No compiler pass infers the selection yet.

## Validation and ownership

The private scanner keyword supplies a frozen selection for one call.
The wrapper accepts exact str field names. Each record key goes through
normal hybrid recognition, including memoization. A set lookup decides
whether its value is needed. The discard state propagates recursively
and is restored before handling the next field. Discarded containers
use a temporary reference to None and skip insertion. The ordinary
grammar still checks delimiters, numbers, literals and recursion depth.

For unused values, builtin float conversion and builtin integer conversion
up to 19 digits can stop after lexical validation. Longer integers take
the regular path, preserving Python's decimal digit limit. The string
loop validates simple and Unicode escapes without constructing a result.
Suspicious sequences go back to the original scanner from the opening
quote for precise errors. Key strings, large integers, constants and
custom numeric callbacks can still create temporaries. Container hooks
are rejected in projection mode because they could observe omitted data.

## Reproduction

Build the [integer experiment](../README.md) then run sh build.sh in
../keys. Keep W set to the same GIL CPython 3.16 executable. From here:

```sh
export WEAVE_MODE=indexed PYTHONHASHSEED=1
sh build.sh
sh check.sh
sh sanitize.sh
sh run.sh
PYTHONPATH="$PWD/project" "$W" -c 'from projection import compile_projection; print(compile_projection(["a"])("""[{"a":1,"b":2}]"""))'
```

The JSON suite ran 259 tests with one skip. The extension passed 4,451
projection comparisons against filtering after decoding plus explicit
hook checks, and the earlier 1,812-case key suite. Both differential
runs also passed with ASan and UBSan on the extension, leak checks off.

## Results

| Consumer | vs original | vs hybrid |
| --- | ---: | ---: |
| 2 of 40 numeric fields | 4.66× | 1.86× |
| 10 of 40 | 3.49× | 1.68× |
| 20 of 40 | 2.64× | 1.16× |
| 40 of 40 | 1.61× | 0.78× |
| 2 of 2 | 1.55× | 0.81× |
| 2 of 40 shuffled | 4.74× | 2.44× |
| 38 unused floats | 7.93× | 6.93× |
| 38 unused escaped strings | 6.16× | 4.54× |
| 38 unused nested objects | 5.76× | 4.05× |

On 256 numeric records, the two-field product sum took 423 allocator
requests totaling 57,265 bytes versus 10,238 and 683,433 with hybrid
or 30,677 and 1,523,835 with original. These are warmed Python MEM and
OBJ requests, not peak memory or energy. In the [initial trial](first.csv),
escaped values still went through full string conversion, costing 39,335
requests instead of 423. Escaped keys remain expensive (10,113 requests).

Use hybrid when all fields matter. Even plain full decoding through
the projection-capable extension showed possible overhead (0.93× hybrid
for keep20, CPU range 0.78–0.98). Investigate separate entry paths and
caching the keep decision alongside a verified key before general use.

[Raw times](times.csv), [original comparison](summary.csv) and
[hybrid comparison](vs-hybrid.csv) use the same interpreter and four
extensions/modes in column order. Base uses the original _json, hybrid
includes integer and key recognition, project reuses a prepared decoder,
and plain calls json.loads in the projection build. Setup is excluded.
All consumers compute the same result across variants, checked by digest.
The two-field consumer sums products. Larger selections sum field values.
Each CPU (1–5) runs 12 paired rounds in randomized order with persistent
workers and process CPU timing. Speedups are medians of CPU medians of
paired ratios. Low and high are CPU extrema, not confidence intervals.
Absolute timings are aggregated separately.
