# Carrying parsed integers through arithmetic

The [implicit decimal build](../inputs/README.md) creates Python integer
operands before multiplication and addition. This experiment lets small
intermediate results travel in tagged interpreter stack slots. It leaves
the application source, Python integer ABI and public interpreter unchanged.

## Two experiments

1. [native.patch](native.patch) adds the private tier-one WEAVE_ARITH
   instruction, magic 53714. The compiler accepts bounded trees of addition
   and multiplication rooted in previously recognized integer parses.
   Slice bounds must be integer literals or omitted. Right operands can
   also be integer literals. Depth is bounded at eight. A nested eligible
   expression inside a larger one can still finish independently.
2. [signed.patch](signed.patch) builds on the first patch. The original
   parser missed both fields in the negative-number test. This version
   accepts an optional ASCII sign only for arithmetic, within the same
   eight-character limit. A bare sign falls back. INT_MIN is reserved
   for failure. The tagged operand can now have either sign.

WEAVE_PARSE bit 6 requests a tagged value on success. Bit 7 enables
the arithmetic sign rule. WEAVE_ARITH bit 0 selects multiply instead of
add. Bit 1 ends propagation and emits a Python object. Compiler emission
follows the original expression tree in evaluation order. Calls on fallback
keep their original argument count. Each arithmetic step accepts only tags
or exact compact ints, computes in int64_t with input magnitudes limited to
INT_MAX on this host, and boxes results outside the propagation range.
A later step can use the native path again if its operands qualify.
For other operands it boxes tags and invokes PyNumber_Add or
PyNumber_Multiply so reflected operations, subclasses and exceptions
remain possible. It never replays a completed subtree.

## Findings

[Original prototype](summary.csv) and [negative and wide controls](stress.csv)
compare against stock and implicit on the same hardware. The first version
reached 3.079× stock and 1.224× implicit on timestamps. Signed-only rows
measured 0.719× stock. The [signed revision](signed/summary.csv) and its
[stress run](signed/stress.csv) use fresh measurements of both baselines.

| Signed revision | vs stock | vs implicit | vs implicit, five CPU extrema |
| --- | ---: | ---: | ---: |
| Timestamp to seconds | 3.175× | 1.166× | 1.082–1.440 |
| Timestamp with explicit base | 3.189× | 1.150× | 1.061–1.262 |
| Fixed decimal fields | 2.595× | 1.113× | 0.784–1.220 |
| Fixed fields with explicit base | 2.733× | 1.109× | 1.094–1.341 |
| Hex packet | 2.861× | 1.224× | 0.952–1.634 |
| Fixed fields inside JSON strings | 1.972× | 1.062× | 0.947–1.099 |
| Two negative fields | 2.440× | 3.084× | 2.953–3.548 |
| Positive then negative | 2.430× | 2.283× | 2.051–2.409 |
| Positive then 71-bit integer | 1.138× | 1.036× | 0.905–1.053 |

The CSV, numeric JSON, boxed ID list, direct formatted label and
amortization workloads have no targeted arithmetic in their kernels.
Timings on these controls can still move with build layout and load.

### Constructions and allocator traffic

[Diagnostics](signed/count.csv) for 4,096 timestamps recorded 12,288
intermediate and 4,096 final native operations. The implicit build created
14,835 non-small integer results via medium_from_stwodigits. The signed
revision created 4,027 via _PyLong_FromMedium, all for final output.
The remaining final values fit in the small-integer pool. This removes
10,808 non-small constructions, about 73%. Free-list reuse explains why
calls to PyObject_Malloc in those paths dropped by only one, from 3,928
to 3,927. Total allocation requests went from 3,967 to 3,966.
The incremental win concerns CPU work. No energy or RSS measurements
were made.

The diagnostic patch extends the previous counters to include the
specialized compact arithmetic helper. Counts refer to the indicated
construction paths and their malloc calls, not every integer created by
the process. Trace markers count arithmetic fast-path entries by final
flag. For these timestamp inputs all intermediates fit the tag range.

### Reproduction

Follow the [input build](../inputs/README.md) for the stock and implicit
interpreters, dependencies, allocator extension and PYTHONPATH. On a
separate implicit tree apply native.patch, then optionally signed.patch.
Regenerate cases with make regen-cases PYTHON_FOR_REGEN=python3.13 and
rebuild. Use distinct trees and bytecode cache roots even for the two
arithmetic variants. This is a GIL-enabled CPython 3.16.0a2+dev experiment
at 061e71b on Linux x86-64, GCC 14.2, -O2 -g0, without PGO or JIT.

From this directory set STOCK, IMPLICIT, NATIVE and SIGNED to absolute
interpreter paths. Keep the frozen input harness on PYTHONPATH.

```bash
set -e
export PYTHONHASHSEED=1 PYTHONPATH="$PWD/../inputs:$PYTHONPATH"
export WEAVE_MODE=indexed
for exe in "$NATIVE" "$SIGNED"; do
    export CACHES="$(mktemp -d)"
    for suite in test_arith.py ../inputs/test_decimal.py ../test_radix.py; do
        PYTHONMALLOC=debug "$exe" -X dev -X pycache_prefix="$CACHES/test" "$suite"
    done
    unset WEAVE_SIGNED WEAVE_REPEAT
    dir=.
    if [ "$exe" = "$SIGNED" ]; then export WEAVE_SIGNED=1; dir=signed; fi
    for run in cpu stress; do
        unset WEAVE_STRESS
        if [ "$run" = stress ]; then export WEAVE_STRESS=1; fi
        for cpu in 1 2 3 4 5; do
            python3 bench.py "$cpu" "$STOCK" "$IMPLICIT" "$exe" > "$dir/$run-$cpu.csv"
        done
        python3 report.py
    done
done
unset WEAVE_SIGNED WEAVE_STRESS
export WEAVE_REPEAT=1 CACHES="$(mktemp -d)"
for cpu in 1 2 3 4 5; do
    python3 bench.py "$cpu" "$STOCK" "$IMPLICIT" "$SIGNED" > "repeat/cpu-$cpu.csv"
done
python3 report.py
```

Use count.patch in separate diagnostic copies of implicit and the
arithmetic build. Also apply trace.patch for native or signed/trace.patch
for signed in the arithmetic diagnostic tree. Run python3 count.py with
the two diagnostic interpreter paths and a fresh CACHES directory.
Never time instrumented interpreters.

Each case uses three resident workers on the same pinned CPU. Nine
balanced rounds measure process CPU including result list teardown.
The driver checks a separate batch against independent expectations and
compares all three hashes. Ratios use the median paired ratio per CPU,
then the median and extrema of five CPU medians. Ranges describe spread,
not confidence intervals. The shared host had some concurrent builds and
tests on other cores. Each CSV uses native for its arithmetic candidate.

### Repeat and checks

A [fresh-process repeat](repeat/summary.csv) with another order seed
put timestamps at 2.829× stock and 1.092× implicit (0.908–1.119×).
All six arithmetic workloads again had median gains over implicit,
although several CPU ranges crossed parity. The boxed list moved from
0.959× implicit to 0.997×, and direct labels from 0.938× to 1.004×.
Neither control showed a consistent regression across runs.

Both variants matched all 30 prior ensemble output hashes. The signed
revision passed seven arithmetic and five decimal tests plus the parent
39-test suite (one skip). The 1,213-test CPython subset completed with
13 skips on one pinned CPU. Both variants passed with 12 skips on three
CPUs. Checks include overflow beyond 64 bits, sign-only fields, custom
operators, invalid later fields, tracing, marshal and differential tests.
The measurements do not establish compatibility with other word sizes,
free-threading or tier-two execution.
