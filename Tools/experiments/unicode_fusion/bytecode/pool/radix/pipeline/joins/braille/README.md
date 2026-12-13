# Direct glyph emission for Plotille 6.0.5

The [profile](../../screens/README.md) counted 17,794 blank glyphs among
20,480 cells. Can we avoid constructing a Python character for each one?
Here we specialize a reviewed producer and consumer in an opt-in adapter.
This is a library-specific experiment, not an automatic compiler rewrite.

The reviewed producer selects a marker or chr(0x2800 + mask), then calls
color with foreground, background and expanded keyword arguments. Color
returns its input immediately when both colors are None. Check that the
call itself would be valid too. For example, an extra unexpected keyword
must raise even if color would otherwise be an identity. On the eligible
path every cell contributes exactly one code point from U+2800 to U+28FF.
Even U+2800 occupies a cell. That establishes the final length and storage
width given the row separator. Write the reversed rows into one allocation.

[Adapter](adapter.py) assumes freshly imported, trusted, hash-pinned
sources. It checks key class and function bindings at entry and declines
under ordinary profiling/tracing. [Native code](glyphs.c) resolves inline
attribute indices by name once per canvas. It accepts rectangular exact
lists, exact Dots instances with valid inline storage and exact 8-bit-range
integer masks, no marker, no colors and an exact dict with just mode.
The separator must be an exact string and fit the chosen width when used.
A miss discards the private buffer and invokes the original method without
having called any user conversion. There is no persistent result cache.

The implementation depends on private GIL CPython 3.16 object and key
layouts. Rebuild against that tree. There is no stable ABI, free-threading,
general monkey-patching, frame inspection, auditing or monitoring guarantee.
It assumes stable bindings and inputs during the call. It does not remove
the original Dots objects, line drawing or axes. No installed source is
changed. The benchmark temporarily replaces Canvas.plot in its own worker.

## Comparison

[First sweep](summary.csv) and [repeat](repeat/summary.csv) compare the
original Pipeline rendering, direct emission and a variant accumulating
blank runs. Every cell must still be validated. For the captured canvas,
direct emission reached 16.23x and 18.80x versus 15.67x and 13.17x for
runs. Direct is the default. Whole-plot medians varied between 1.30x and
1.59x for direct, with no consistent whole-plot advantage from runs.
The marker and color controls can waste one 2,656-byte allocation and
the late marker can waste a traversal. Their CPU ranges include parity.

The complete plot includes construction, drawing, labels, assembly and
encoding on the original 16 sine series. The canvas case renders those
16 already populated canvases to strings. Each returns a 2,656-byte
object. The collecting list adds 0.1875 requests and 14 bytes per canvas.
Blank and dense are separate 64 by 20 controls, tiny is 2 by 2. Counts
use MEM and OBJ requests and cumulative bytes, separate from timing.
They do not measure peak memory or energy.

Use process CPU times per output, 12 matched rounds in all six orders
twice on each of five pinned CPUs. Report median and extrema of per-CPU
median paired ratios. Extrema are not confidence intervals. Independently
paired ratios need not divide through. The host is shared and results
are noisy. Both native paths matched original captured canvas strings and
full frames, checked against the frozen digest. Six tests passed under
development mode and with ASan and UBSan on the extension alone, leak
detection disabled. The [pilot](pilot/summary.csv) used more temporary
guard objects before switching to live class mapping proxies.

## Replay

Use the [parent build](../../README.md), original screen
dependencies, _requests and absolute interpreter path W with assertions
enabled. From this directory run

```bash
set -e
export W="$PIPELINE" WEAVE_MODE=indexed PYTHONHASHSEED=1 CACHES="$(mktemp -d)"
bash build.sh
"$W" -X pycache_prefix="$CACHES/w" -X dev test_glyphs.py
for cpu in 5 4 3 2 1; do "$W" -X pycache_prefix="$CACHES/w" bench.py "$cpu" > "cpu-$cpu.csv"; done
"$W" -X pycache_prefix="$CACHES/w" bench.py > summary.csv
cd repeat
for cpu in 1 2 3 4 5; do "$W" -X pycache_prefix="$CACHES/w" ../bench.py "$cpu" > "cpu-$cpu.csv"; done
"$W" -X pycache_prefix="$CACHES/w" ../bench.py > summary.csv
```
