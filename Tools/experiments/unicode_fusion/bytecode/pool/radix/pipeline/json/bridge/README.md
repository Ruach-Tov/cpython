# Weave to JSON in one output buffer

This opt-in experiment connects [Weave Pipeline](../../README.md) to the
[v5 JSON split build](../README.md). It accepts trusted source and compiles
a reusable query in an isolated namespace with the real builtin int and
standard json module. Example after building the private extension

```python
from connect import compile_query

send_ids = compile_query(
    'json.dumps([f"{int(s[2:8], 16) * 2 + 1:08d}" for s in rows])'
)
assert send_ids(["AA00000f", "AA000010"]) == '["00000031", "00000033"]'
```

Never pass untrusted source. The helper compiles and evaluates Python code.
Use data as the rows argument. Importing connect does not replace
json.dumps or change existing programs. The normal workload still uses
the original encoder unless the benchmark explicitly selects v5.

## Mechanics

* connect.py checks the comprehension shape against its AST, reads
  WEAVE_PARSE and WEAVE_ARITH operands and the pooled BUILD_WEAVE program
  from the compiled function, and lowers them to a small private tape.
  Literal fragments are JSON-escaped once by v5. The numeric alphabet
  contains no characters requiring JSON escaping.
* bridge.h runs inside v5's split core. It uses the pipeline's
  weave_parse_digits helper and v5's Nested writer, checked size addition,
  byte copies and punctuation emission. The bridge has its own restricted
  arithmetic evaluator and digit emitter. It bypasses per-row bytecode
  dispatch and the encoder's list walk. Timing gains include both effects.
* For padded fields the writer reserves a speculative final Unicode
  buffer, capped at 16 MiB. It checks every width before writing a row.
  When a value needs more digits it drops that buffer and restarts with
  exact sizing. Unpadded fields and larger reservations also use exact
  sizing. The latter path retains four bytes per numeric result, with
  the first 64 values fitting on the stack when the batch fits.
* A missed parse of a short exact string gets a local retry using
  PyUnicode_Substring and PyLong_FromUnicodeObject. This permits signs,
  whitespace, underscores and Unicode digits without abandoning a batch.
  A late unsupported type can still waste almost the entire first pass.
* Only a single synchronous list comprehension over rows, default dumps
  options, supported integer fields, static bounds, addition and
  multiplication can qualify. Runtime containers must be exact lists or
  tuples. Unsupported cases call the compiled Python expression. The
  fast path does no user-defined iteration, subscription or conversion.
  Arithmetic uses checked input ranges and int64_t temporaries.
  The specializer is specific to these private compiler instructions.
  It assumes an ordinary unmodified JSON configuration. Some replacements,
  tracing and profiling force fallback, but there is no general monitoring,
  monkey-patch or free-threading guarantee.

## Measurements

Each row represents a complete call beginning with input records and
ending with a JSON str. Stock is GIL CPython 3.16 at 061e71b. Pipeline is
weave-pipeline-v1. The v5 column times the pipeline producing the actual
list of formatted strings followed by the v5 encoder. Bridge uses the same
interpreter and default v5 bindings plus the private compiled query.
The stock and pipeline controls have the stock encoder. No I/O, UTF-8
encoding, query compilation or input generation is inside the timers.

[Primary results](final/summary.csv) and [independent repeat](rerun/summary.csv)
include all four variants, timings in ns per batch and allocator requests
and requested bytes per call. Each run uses five CPUs, four resident
workers timed serially per CPU, and twelve position-balanced rounds.
Ratios are medians of per-CPU median paired ratios. Extrema describe
variation across CPU medians, not confidence intervals. These are
synthetic string-processing workloads on a shared host, not pyperformance
or predictions of application speedups. Every separate check batch
matched across all four builds.

[Setup and peak memory](costs.csv) uses 21 compilations and three
tracemalloc trials per variant, reporting medians. Inputs, code and plan
are already live when tracing starts. Peak bytes include the returned
string. Allocator traffic is measured separately with the MEM and OBJ
probe. Neither metric measures RSS or energy.

For 4,096 two-field records, 4,139 allocator requests fell to one.
Peak traced memory fell from 332,569 to 69,737 bytes. The result itself
occupies 69,673 bytes. The median setup cost was 0.793 ms. The primary
run's separate time medians suggest recovery of setup cost in about two
large batches. With a single record repeated many times, the same
calculation for the hex query suggests hundreds of calls. Reuse matters.

The first [sizing prototype](main/summary.csv) retained all numbers.
[Direct padded writes](fixed/summary.csv) removed that scratch allocation
but a valid last field with whitespace caused a restart. [Local ASCII
recovery](recover/summary.csv) fixed whitespace. [A repeat](repeat/summary.csv)
still showed a penalty for a last Unicode string. The current revision
extends recovery to Unicode. The early summaries document historical
versions only. The source and full raw data here correspond to final and
rerun.

## Reproduction

Follow the [parent instructions](../README.md) for the disposable GIL
x86-64 build, AVX-512 helpers, PYTHONPATH with _requests and v5 sources.
Use the pipeline compiler tree as TREE. Copy ../binding.py and this
directory's Python files, bridge.h, build.sh and check_sanitized.sh into
the disposable split directory. Run the parent build.sh first to produce
v5.so, splitcore-316.c and splitsinks-316.o. Use absolute interpreter paths.

```bash
set -e
export OPT=-O2 PYTHONHASHSEED=1 CACHES="$(mktemp -d)"
bash build.sh
PYTHONMALLOC=debug "$TREE/python" -X dev -X pycache_prefix="$CACHES/test" test_bridge.py
bash check_sanitized.sh
taskset -c 7 "$TREE/python" -X pycache_prefix="$CACHES/peak" costs.py > costs.csv
for run in final rerun; do
    export CACHES="$(mktemp -d)" SEED=567
    if [ "$run" = rerun ]; then export SEED=38; fi
    mkdir -p "$run"
    for c in 1 2 3 4 5; do
        python3 bench.py "$c" "$STOCK" "$TREE/python" "$TREE/python" "$TREE/python" > "$run/cpu-$c.csv"
    done
    python3 report.py "$run"
done
```

Ten tests passed with the debug allocator and again with AddressSanitizer
and UndefinedBehaviorSanitizer on the bridge translation unit. Leak
detection was disabled. The interpreter and external helper objects were
not sanitizer builds.
