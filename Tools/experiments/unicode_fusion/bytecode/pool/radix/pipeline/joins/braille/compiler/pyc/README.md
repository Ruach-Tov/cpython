# Weave compiler v1 experiment

This opt-in import hook moves character-plan analysis to bytecode
generation. Supply a trusted import directory. No application name, method,
field name, glyph range or cell type is configured. It uses the
[generic native executor](../plan.c) and the GIL 3.16 Pipeline build.

* On a cache miss, [analysis](analyze.py) finds candidate renderers and
  describes member reads, chr expressions and helper identity branches.
  It appends immutable tuples to the relevant code objects' constant pools
  and inserts a guard before the original return. A module-level index
  points to the candidate methods. Ordinary Python bytecode is retained
  as the fallback. No native pointers, class identities or offsets are saved.
* The [loader](weave_cache.py) stores these code objects in a checked-hash
  .pyc with a separate opt-weave1co0 filename at optimization level zero.
  Levels 1 and 2 get their own caches. Bump the cache discriminator when
  changing the lowering or metadata schema. Warm imports read and hash the
  source but do not parse it. Standard imports use a separate cache.
* The first eligible call runs normally. On the second, the [linker](link.py)
  observes the first cell in rendering order and binds the cached descriptions
  across modules. It validates live classes, property getters, defaults,
  helper and builtin bindings. It does no source parsing or code generation.
  Native emission validates every cell. Only one binding is retained per
  site. A guard miss drops it. Unsuccessful discovery backs off seven calls.
  The diagnostic hit count saturates at 127 to avoid allocating a counter
  on every call.
* This is ordinary import-time transformation under an enabled hook. It
  does not modify CPython's default import system on disk, add a new uop,
  replace a method at runtime, or require a modified Plotille package.

## Try it

Build the parent extension with the [compiler instructions](../README.md).
Use the matching Pipeline interpreter, Plotille 6.0.5, screen dependencies,
and _requests on PYTHONPATH for the allocation benchmark. From this directory

```bash
set -e
export W="$PIPELINE" WEAVE_MODE=indexed PYTHONHASHSEED=1 CACHES="$(mktemp -d)"
bash build_boundary.sh
export PYTHONPATH="$PWD/..:$PYTHONPATH"
"$W" -X pycache_prefix="$CACHES/check" smoke.py
"$W" -X pycache_prefix="$CACHES/check" smoke.py
"$W" -X pycache_prefix="$CACHES/test" -m unittest test_pyc test_boundary
```

The first smoke process should compile 12 Plotille modules. The second
should load 12 and never import analyze. Both should discover the same
cell type and plan. The smoke test inspects the site after ordinary plots.

To opt in for imports below one directory, launch a trusted application
with the following command. The entry script itself is run via runpy.
Only imported source modules below the chosen root are candidates.

```bash
"$W" run_weave.py /absolute/import/root /absolute/path/to/script.py
```

## Boundaries

Supports ordinary synchronous top-level Python classes and the restricted
join, map, property, arithmetic and helper shapes of the prior compiler.
A source prefilter can miss unusual spellings. Cases outside the supported
subset stay in Python. This loader requires source and a matching native
extension. Private importlib internals and object layouts are version
specific. Use trusted sources and cache directories only. The experiment
assumes stable globals and ordinary class construction. It makes no general
guarantee for arbitrary monkey-patching, simultaneous mutation, auditing,
monitoring, reference counts, inspection of frames or code constants.
Site state can retain one cell class and its dependencies until a miss or
module teardown. Tie the hook to a narrow directory, not the entire stdlib.

## Replay measurements

Each sweep uses five pinned CPUs. On each CPU four pairs of fresh processes
per condition measure import with and without the hook. Seed unrelated
dependencies, then remove only Plotille bytecode under a fresh test cache
for the cold condition. Warm processes must report 12 cache hits with no
analyzer import. Total includes hook setup and Plotille import, excluding
interpreter launch, path discovery and rendering. The first three calls
time a blank 64 by 20 canvas, including live binding on call two.

A separate pair of warmed workers alternates order over ten paired rounds
per CPU for complete plots and blank canvases. The 16-frame series includes
UTF-8 encoding and is checked against the frozen SHA-256 reference in every
round. The comparison is with the same Pipeline executable using ordinary
imports. Counts come from a separate MEM and OBJ probe. They describe
requests, not RSS. Timings use process CPU time. Speedups are medians of
per-CPU median paired ratios, with extrema across CPUs. Delta is the median
of individual paired time differences. Absolute medians are independent.
Shared-host variation is considerable, especially for individual calls.

```bash
export CACHES="$(mktemp -d)"
for cpu in 5 4 3 2 1; do "$W" -X pycache_prefix="$CACHES/main" bench.py "$cpu" > "cpu-$cpu.csv"; done
"$W" -X pycache_prefix="$CACHES/main" bench.py > summary.csv
cd repeat
export CACHES="$(mktemp -d)"
for cpu in 1 2 3 4 5; do "$W" -X pycache_prefix="$CACHES/main" ../bench.py "$cpu" > "cpu-$cpu.csv"; done
"$W" -X pycache_prefix="$CACHES/main" ../bench.py > summary.csv
```

## Results

| Metric | [Sweep](summary.csv) | [Repeat](repeat/summary.csv) |
| --- | ---: | ---: |
| Cold import including hook, median paired extra CPU | 19.93 ms | 32.26 ms |
| Warm import including hook, median paired extra CPU | 0.28 ms | 0.23 ms |
| Warm process second render including binding | 146 µs | 145 µs |
| Full plot speedup | 1.320x | 1.200x |
| Blank canvas speedup | 27.05x | 23.60x |

Every CPU median favored the optimized complete plot in both sweeps.
Warm import ranges spanned parity. The measurements do not establish
a precise warm penalty. The blank canvas retained one 2,656-byte allocation.
A [pilot](pilot/summary.csv) before removing AST dumps, adding a source
filter and indexing sites had substantial cold overhead. It is not pooled
with the two final sweeps.

Nine subprocess tests passed including same-size source invalidation
with preserved timestamp, a truncated cache, no-write operation, ordinary
import isolation, cell class changes, property changes, keyword errors,
side effects and exception order. Smoke checks also ran at -O and -OO.

## Trimmed lengths and safe startup

[Boundary queries](boundary/README.md) now use the same import hook and
module index. Build both extensions before enabling the hook. The finder
excludes this directory tree and the parent derive.py even under broader
real paths. Imports needed during cold analysis bypass the hook on the
compiling thread. This leaves bootstrap dependencies unoptimized.
