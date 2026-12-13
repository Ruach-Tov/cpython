# Digital rain runtime profile

The two builds use CPython 3.16.0a2 at 061e71b, GCC 14.2 with the GIL
enabled. The experimental build adds the [indexed variant](../README.md)
only, so every subscription goes through CPython. TerminalTextEffects
0.15.0 renders the original seeded 80 by 24 Matrix workload. We warm
32 frames, then retain UTF-8 output from 64 frames with no pacing or
terminal writes. All passes check the original length-prefixed SHA-256.

## Isolated comparison

| Variant | Median µs/frame | Speedup over uncached stock | CPU range |
| --- | ---: | ---: | ---: |
| Stock | 539.7 | 1.00× | — |
| Indexed Weave | 514.7 | 1.03× | 0.92–1.20 |
| Stock + RGB tuple cache | 476.2 | 1.23× | 1.06–1.26 |
| Indexed + RGB tuple cache | 447.7 | 1.28× | 1.05–1.37 |
| Stock + ANSI cache | 427.7 | 1.25× | 1.12–1.40 |
| Indexed + ANSI cache | 415.0 | 1.32× | 1.16–1.41 |

Caching finished sequences sped up indexed Weave by 1.26× over its
own uncached run (1.12–1.43×). With both builds caching ANSI, indexed
versus stock was 1.06× (0.92–1.18×). Most of the demonstrated gain is
available to the application on either interpreter. Caching _color
bypasses parsing too. A Weave cache keyed on already evaluated field
values would still pay that parsing cost. The [post-parse control](post-summary.csv)
measures just that case, using three separate indexed workers. It compares
the original helper, the same RGB path split into parsing and formatting,
and a 16-entry LRU around the split formatter keyed on location and RGB
tuple. Each block still parses every input. The split formatter still
uses the same indexed f-string. Every block matched the frozen output.

Despite 6,554 hits, post-parse caching achieved only 0.963× (0.929–0.974)
versus the uncached split helper and 0.972× (0.907–0.988) versus the
original indexed code. A Python-level lookup on a newly built RGB tuple
did not pay here. This does not measure a native inline cache. A more
promising target is repeated conversion of the same exact source string
before the integer tuple is built.

## Where time goes

[Indexed cProfile](indexed-calls.csv) aggregates three replays.
Inclusive rows nest and must not be added. The last two rows count all
calls of the respective method in the replay.

| Function | Calls per replay | Self | Inclusive |
| --- | ---: | ---: | ---: |
| RainColumn.tick | 1,505 | 14.2% | 84.5% |
| Animation.set_appearance | 6,565 | 13.9% | 56.5% |
| CharacterVisual.format_symbol | 6,565 | 9.8% | 32.4% |
| _color | 6,565 | 5.2% | 19.1% |
| _hex_to_int | 6,565 | 11.7% | 12.7% |
| Terminal._update_terminal_state | 64 | 9.1% | 12.4% |
| str.join | 1,600 | 1.7% | 1.7% |
| str.encode | 64 | 0.3% | 0.3% |

The [stock profile](stock-calls.csv) has the same call counts at these
sites. A separate 60-replay [sampling pass](indexed-sample.csv) also
points to column updates, terminal state and RGB parsing. Python delivers
SIGPROF at interpreter checkpoints. The small number of delivered samples
and bias toward those checkpoints limit interpretation. cProfile adds
per-call overhead. Neither profile measures individual native instructions.
Use the separate paired runs for timing comparisons.

## Repeated work

There are 11 distinct (color, location) inputs and 257 different finished
symbol strings among 6,565 calls. In the [reuse trace](reuse.csv), an
eight-entry LRU would serve 88.6% of the color calls versus 9.9% of the
finished symbol strings. A 16-entry color cache has 6,554 hits and 11
misses starting cold. Finished symbol counts measure output repetition,
not whether the application can safely skip calls.

[Allocator measurements](allocations.csv) use three separate indexed
replays per case. Median MEM and OBJ requests per frame fell from 1,325
to 915 with parsed RGB caching and 813 with ANSI caching. Requested
bytes per frame fell from 183,489 to 167,033 and 160,983 respectively.
These are cumulative requests, not RSS or live memory. Cache creation is
outside the measurement and filling it is included.

## Timing protocol

Each measured block starts with a newly prepared animation and, when
applicable, a fresh functools.lru_cache(maxsize=16) around _hex_to_int
or _color. The original helpers are restored after the measured interval.
No source edits to the renderer or interpreter are needed. This is a
workload-specific diagnostic that assumes deterministic helper behavior
for the observed exact strings and integers. Python code in general can
observe lookup, formatting, identity and function replacement. The
interpreter cannot freely memoize calls with those effects.

We use CPU time for rendering and encoding, excluding initialization,
warmup, hashing and profiler instrumentation. Each CPU (1–5) runs 12
paired rounds after a warm pass. We randomize then rotate order for
position balance. Ratios are medians of within-CPU median paired ratios.
The ranges span those five medians, not confidence intervals. Independent
median times need not divide to the reported ratios. The first [pilot](summary.csv)
shares one worker across the indexed variants. The [isolated comparison](isolated-summary.csv)
uses six separate workers and adds the two cache controls on stock.

## Reproduce

Use [the build and dependency instructions](../../baseline/README.md).
Set CONTROL to the stock binary and TRIAL to the indexed binary, using
absolute paths. Keep each build's caches separate. The allocator probe
requires _requests on PYTHONPATH. From this directory run

```sh
export PYTHONHASHSEED=1 CACHES="$(mktemp -d)"
for label in stock indexed; do
    exe="$CONTROL"
    if [ "$label" = indexed ]; then exe="$TRIAL"; fi
    PYTHONPYCACHEPREFIX="$CACHES/$label" taskset -c 2 "$exe" probe.py calls 3 > "$label-calls.csv"
    PYTHONPYCACHEPREFIX="$CACHES/$label" taskset -c 2 "$exe" probe.py sample 60 > "$label-sample.csv"
done
PYTHONPYCACHEPREFIX="$CACHES/indexed" "$TRIAL" reuse.py allocations.csv > reuse.csv
python3 compare.py > raw.csv
python3 compare.py raw.csv > summary.csv
ISOLATED=1 python3 compare.py > isolated.csv
ISOLATED=1 python3 compare.py isolated.csv > isolated-summary.csv
POST=1 python3 compare.py > post.csv
POST=1 python3 compare.py post.csv > post-summary.csv
```
