# Weave slice parsing and integer rendering

The [composed pipeline](pipeline/README.md) connects native arithmetic to integer presentation in f-strings.

The [arithmetic experiment](arithmetic/README.md) carries parsed integers through guarded addition and multiplication.

The [input ensemble](inputs/README.md) adds profiling, an amortization printer and an optional implicit-decimal patch.

For the current cache-free build and full comparison see [the ensemble rerun](ensemble/README.md). The results below preserve the earlier cache experiments.

These experiments extend the [indexed compiler](../subscript/README.md).
Digital Rain and its library run unchanged, without a Python cache wrapper.
The useful change here is fusion. Leave both optional caches off for
general workloads.

## Results

The [main comparison](tagged-summary.csv) measures seven configurations
of GIL-enabled CPython 3.16.0a2 at 061e71b, GCC 14.2, -O2 -g0, no PGO
or JIT. Plain denotes tagged fusion with caches off. Speedups are paired
ratios of baseline CPU time to plain CPU time.

| Workload | vs stock | Five CPU range | vs boxed fusion |
| --- | ---: | ---: | ---: |
| Parse two hex digits | 2.05× | 1.95–2.80 | 1.03× |
| Three padded decimal fields, 11 inputs | 6.08× | 5.54–7.88 | 1.21× |
| Three padded decimal fields, 4,096 inputs | 5.98× | 5.79–6.61 | 1.19× |
| 24-bit binary, 4,096 inputs | 3.65× | 2.91–4.78 | 1.14× |
| Uppercase hex, 4,096 inputs | 3.46× | 3.17–4.20 | 1.13× |
| 64-bit padded binary, 4,096 inputs | 2.52× | 2.38–3.37 | 1.10× |
| TerminalTextEffects color helper | 1.66× | 1.49–1.82 | 1.00× |
| Digital Rain, per frame | 1.11× | 1.01–1.20 | 0.99× |
| Leading whitespace, ordinary fallback | 0.82× | 0.71–0.85 | 1.02× |

The decimal microbenchmark uses a synthetic expression of this form.

```python
f'{int(s[:2],16):03d}.{int(s[2:4],16):03d}.{int(s[4:],16):03d}'
```

Across 4,096 different inputs it used 1.01 allocator requests per output
versus 9.88 for stock. Requested bytes fell from 507 to 121. The final
integer handoff improved this case by 1.19× (1.09–1.31) over boxed fusion.

Digital Rain has a real list comprehension and a tuple between conversion
and display, so it only uses the slice parser and existing field renderer.
The tagged handoff cannot optimize across that boundary. Its 64-frame
replay used 1,017 requests and 170,256 requested bytes per frame versus
1,735 and 201,339 for stock and 1,325 and 183,489 for indexed. Speedup
over indexed was 1.04× (0.98–1.19), so that incremental timing remains
uncertain. Allocation measurements count cumulative MEM and OBJ requests,
including the batch list. They do not measure RSS or physical memory traffic.

The leading-space test uses valid input outside the fast grammar. It took
about 22% longer than stock. It pays for the guard, slice fallback and
additional bytecode. The broader syntax and frequent misses deserve more
work before enabling the optimization outside the experiment.

## What the compiler does

[radix.patch](radix.patch) emits WEAVE_PARSE for syntactic calls to
int with two positional arguments, a slice of a name with no step and
a literal exact integer base from 2 through 36. The loaded callable, source
and both bounds are evaluated once in order. At runtime the loaded object
must be the builtin int, with exact ASCII str input, exact compact integer
bounds or None, and no monitoring data on the code object. Parse one
through eight valid unsigned ASCII digits directly from the normalized
slice, limiting the result to INT_MAX. No substring is needed on a hit.
The miss path evaluates the subscription and executes an ordinary CALL
with the already loaded callable. This preserves shadowing, custom slicing,
conversion errors and support for signs, whitespace, separators, Unicode
digits and larger values. The compiler emits extra branches, so exact
tracing positions and instruction counts can differ.

The pooled format descriptor retains the spelling for fallback. Its low
byte encodes minimum width and its high byte selects decimal (zero),
binary, octal or either hex case. The recognized format subset is a
presentation letter with optional zero padding through width 64. Wider
values and custom formatting retain Python's fallback behavior.

[unbox.patch](unbox.patch) lets a directly consumed f-string field set
bit 6 of WEAVE_PARSE. In that case an eligible result travels in CPython's
tagged stack representation to BUILD_WEAVE. Unsupported values take
the ordinary call and WEAVE_FIELD path. Standalone calls still produce
real Python integers. The first experimental instruction mishandled the
callable's stack slot during bootstrap. The corrected version transfers
ownership explicitly on success and closes it on error. Both final builds
completed bootstrap and the regression tests.

## Bounded result caches

Both are opt-in and direct mapped. In a fresh process, setting
WEAVE_NUMBER_CACHE=1 enables 64 slots of parsed values, keyed by copied
digits, length and base. WEAVE_RENDER_CACHE=1 enables 32 slots of complete
short ASCII results. Its key serializes text with length prefixes and
integer fields with a type tag, numeric format and signed value. Keys
and results each have a 64-byte cap. A hit requires exact comparison
and returns a fresh Unicode result. Callbacks still run at field evaluation.
The keys contain no borrowed pointers. A collision replaces an entry.
Unset the variables to disable, since presence alone enables them.

The experimental tables reserve about 5.1 KiB of native thread-local
storage per thread, even when disabled. They can retain raw input and
output bytes until replacement or thread exit and are not partitioned by
subinterpreter. This design needs lifetime and isolation review before
production use. No Python object is retained.

In the [diagnostic trace](hits.csv) the warm Digital Rain replay had
18,630 out of 19,695 number hits and 6,564 out of 6,565 render hits.
Render-only measured 1.029× over plain (1.019–1.138), number-only
1.027× (0.931–1.091) and both 0.999× (0.979–1.024). Both caches
delivered only 0.638× plain speed on the varied decimal workload and
0.610× on the prompt. Computing keys and comparing bytes is real work.
A hit skips conversion or filling but still incurs lookup and result
construction. The application-level ANSI cache in the [prior experiment](../subscript/rain/README.md)
also avoids earlier parsing and helper calls, a different optimization.

## Validation and reproduction

Use [the build instructions](../../BUILD.md) and [pooled build](../README.md).
Start with separate stock and indexed trees. Apply index.patch after
pooled.patch, omitting fuse.patch. For boxed apply radix.patch on top
of indexed and for tagged also apply unbox.patch. Use another tagged
tree with trace.patch only for diagnostic counters. Regenerate cases
and rebuild in each tree with separate caches. Boxed and tagged use
private magic numbers 53712 and 53713.

Each final build ran 1,213 CPython tests from the parent suite with
12 skips and no failures. The focused suite ran 39 tests in each cache
mode on each build with one skip for the unrelated tuple-reuse opcode.
Coverage includes callable shadowing, hook order, errors, all input bases,
integer boundaries, representation changes, marshaling, monitoring,
suspended generators, GC, unwinding, reference balance and cache collisions.
All 15 original non-JSON workload hashes matched with both caches on
and both off for each build. The experiments target Linux x86-64 GIL
builds. Free threading, JIT and 32-bit execution were not tested.

From this directory, use absolute paths for the five executables. Set
PYTHONPATH as in the parent benchmark, including _requests. Keep the
WEAVE cache variables unset except where intentionally enabled.

```sh
export PYTHONHASHSEED=1 CACHES="$(mktemp -d)"
export WEAVE_MODE=indexed
for exe in "$BOXED" "$TAGGED"; do
    export PYTHONPYCACHEPREFIX="$(mktemp -d)"
    PYTHONMALLOC=debug "$exe" -X dev test_radix.py
    WEAVE_NUMBER_CACHE=1 PYTHONMALLOC=debug "$exe" -X dev test_radix.py
    WEAVE_RENDER_CACHE=1 PYTHONMALLOC=debug "$exe" -X dev test_radix.py
    WEAVE_NUMBER_CACHE=1 WEAVE_RENDER_CACHE=1 PYTHONMALLOC=debug "$exe" -X dev test_radix.py
    "$exe" check_apps.py
    WEAVE_NUMBER_CACHE=1 WEAVE_RENDER_CACHE=1 "$exe" check_apps.py
done
unset PYTHONPYCACHEPREFIX
python3 bench.py "$STOCK" "$INDEXED" "$BOXED" > raw.csv
python3 bench.py raw.csv > summary.csv
export CACHES="$(mktemp -d)" TAG_RUN=1
python3 bench.py "$STOCK" "$INDEXED" "$BOXED" "$TAGGED" > tagged.csv
python3 bench.py tagged.csv > tagged-summary.csv
yes go | TRACE_RADIX=1 WEAVE_NUMBER_CACHE=1 WEAVE_RENDER_CACHE=1 PYTHONPYCACHEPREFIX="$(mktemp -d)" "$DIAGNOSTIC" bench.py worker both > /dev/null 2>trace.log
python3 hits.py <trace.log >hits.csv
```

The [earlier boxed run](summary.csv) used 12 rounds per CPU. Its plain
label refers to boxed fusion. The main comparison uses 14 rounds per CPU,
with one worker per configuration, shuffled and rotated for position
balance. Process CPU includes output collection, excludes hashing and
setup, and includes encoding only for the unmodified rain replay. Ratios
are medians of per-CPU median paired ratios across CPUs 1–5. Ranges are
descriptive extrema, not confidence intervals. Some builds and tests
overlapped on a shared machine. Raw data in [data](data/) is split by
CPU with one header per file. Round -1 records allocator requests and
requested bytes for a batch. Other rounds record CPU ns per batch.
