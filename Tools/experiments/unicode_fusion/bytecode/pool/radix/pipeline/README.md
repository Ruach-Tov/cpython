# Direct arithmetic results in Weave fields

[Pipeline patch](pipeline.patch) applies after both [arithmetic patches](../arithmetic/README.md)
at weave-native-arithmetic-v1 (5b6eaf4). It changes private bytecode magic
from 53714 to 53715. No changes to application code or the public string ABI.

For example, the fast path for
`f"{int(s[2:4], 16) * 2 + 1:04d}"` uses WEAVE_PARSE, WEAVE_ARITH 8,
WEAVE_ARITH 4, WEAVE_FIELD and BUILD_WEAVE. The parse retains its existing
guards and fallback branch. WEAVE_FIELD transfers a tagged integer directly
to BUILD_WEAVE. Object results still go through the original field logic,
including immediate custom formatting before evaluating later fields.

## Encoding

The compiler packs (operation << 2) | destination. Decode with >> 2 and
& 3. Addition is operation 1 and multiplication is 2. Destination 0 requests
a native value when possible, 1 requires a Python object. Destinations 2
and 3 are reserved. Unknown operations and destinations raise SystemError.

| Operation | Native | Python object |
| --- | ---: | ---: |
| Add | 4 | 5 |
| Multiply | 8 | 9 |

The supported arithmetic subset, integer range, literal formats, maximum
field count and original single-field profitability guard still apply.
A lone field with default presentation stays on the object path. So do
grouping, dynamic specifications and explicit conversions. Oversized
values use Python objects. The compiler makes the decision for the entire
joined string, so an unsupported sibling can prevent fusion.

## Results

Ratios above one favor the pipeline. Two independent sets of five pinned
CPU runs used fresh worker processes and different order seeds. The first
two columns compare with stock 3.16.0a2+dev at 061e71b. The last two
isolate the change relative to the signed arithmetic milestone.

| Workload | Stock | Stock repeat | Milestone | Milestone repeat |
| --- | ---: | ---: | ---: | ---: |
| Two hex digits, scale and pad | 4.25 | 4.51 | 2.76 | 2.88 |
| Six hex digits, scale and pad | 4.18 | 4.46 | 2.67 | 2.84 |
| Signed decimal score | 4.16 | 3.92 | 2.40 | 2.32 |
| Timestamp to labeled seconds | 4.11 | 4.05 | 2.23 | 2.34 |
| Decimal and hex fields | 5.70 | 6.09 | 3.93 | 3.97 |
| Oversized result | 1.23 | 1.29 | 1.05 | 1.05 |
| Direct render without arithmetic | 5.01 | 5.25 | 1.00 | 1.02 |
| Python integer output | 2.24 | 2.20 | 0.98 | 0.97 |
| Default single field | 1.83 | 1.84 | 0.98 | 1.00 |
| Comma grouping | 1.49 | 1.55 | 1.00 | 1.05 |

[First run](summary.csv) and [repeat](repeat/summary.csv) include per-CPU
extrema. The five targeted cases improved on every CPU in both runs.
The integer output control merits watching, with both ranges crossing
parity. Each batch produces 4,096 results. Timings use process CPU time
including the result list and teardown. Each CPU ran nine matched rounds
of eight batches per build after warmup, with three resident workers in
balanced rotating order. Ratios are medians of per-CPU median paired
ratios. Extrema are descriptive, not confidence intervals. This was a
shared machine with some concurrent builds and tests on other CPUs.

### Did we avoid boxing?

[Separate diagnostic runs](count.csv) count paths into long_alloc,
_PyLong_FromMedium and medium_from_stwodigits including free-list reuse.
The pipeline-only renderer marker counts actual tagged fields. A zero
in that column for the milestone is uninstrumented, not proof that the
older renderer never received a tag. The native and boxed request columns
refer to arithmetic fast-path destinations. A native request can still
box a wide value. These are neither RSS measurements nor energy readings.

* The one-byte example produces 1 through 511, already cached on this
  build. Neither build constructs non-small integers there. The milestone
  requests a boxed result 4,096 times. The pipeline passes 4,096 tags to
  the renderer.
* With larger inputs, 4,096 constructions fall to zero. For two fields,
  8,192 fall to zero and the renderer sees 8,192 tags. The two-field batch
  uses 28,711 allocator requests on stock, 20,519 on the milestone and
  4,135 on the pipeline. The last number includes the output strings and
  list growth.
* The wide-result control keeps its object construction paths and reports
  zero tagged fields. Standalone integer output still returns real ints.

## Reproduce

Follow the [arithmetic setup](../arithmetic/README.md) for the GIL-enabled
Linux x86-64 builds, GCC 14.2, -O2 -g0 without PGO or JIT. Apply pipeline.patch
to a separate signed tree, regenerate cases and rebuild. Use a separate
cache root for each executable. Set the parent suite's PYTHONPATH with
_requests and use absolute interpreter paths. From this directory run

```bash
set -e
export PYTHONHASHSEED=1 WEAVE_MODE=indexed
for suite in test_pipeline.py ../arithmetic/test_arith.py ../inputs/test_decimal.py ../test_radix.py; do
    PYTHONMALLOC=debug "$PIPELINE" -X dev -X pycache_prefix="$(mktemp -d)" "$suite"
done
unset WEAVE_REPEAT
for dir in . repeat; do
    export CACHES="$(mktemp -d)"
    if [ "$dir" = repeat ]; then export WEAVE_REPEAT=1; fi
    for cpu in 1 2 3 4 5; do
        python3 bench.py "$cpu" "$STOCK" "$MILESTONE" "$PIPELINE" > "$dir/cpu-$cpu.csv"
    done
    python3 report.py
done
```

For counters apply ../arithmetic/count.patch to both diagnostic trees,
then ../arithmetic/signed/trace.patch to the milestone and trace.patch
here to the pipeline. Rebuild both and run python3 count.py with the two
diagnostic executable paths in that order and a fresh CACHES directory.

All ten benchmark digests matched across builds. The original 30-case
ensemble matched frozen hashes. Six pipeline tests, seven arithmetic
tests and five decimal tests passed. The 39-test parent suite had one
skip. The CPython subset ran 1,213 tests with 12 skips and no failures.
The arithmetic test now checks both encodings by private magic number.
Other architectures, free threading and tier two remain unverified.
