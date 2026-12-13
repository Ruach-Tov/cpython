# Reusable Weave formatting plans

```python
import weave

prompt = weave.compile('[turn {:03d} | room {:03d}] >>> ')
assert prompt.render(42, 7) == '[turn 042 | room 007] >>> '
assert prompt.render_utf8(43, 12) == b'[turn 043 | room 012] >>> '
```

The Python front end parses the template once using CPython's formatter
parser. The native plan owns exact string literals, keyword names, the
original template for fallback and positional indices. It never retains
call arguments or rendered output. Each render binds fresh operands from
the vectorcall arguments, then builds and realizes a short-lived sequence
of [shared instructions](FORMATTING.md). Only the producer plan persists.

Supported fields include automatic, indexed and named slots with the existing
decimal, string and float specs. Empty specs cache the last successful
opcode per slot. Each binding checks exact types and ranges. The GIL protects
this mutable cache. Unsupported syntax, conversions, dynamic widths, missing
arguments, subclasses, unsupported values and strict UTF-8 difficulties use
the original template's format method for the whole call. The speculative
path runs no user formatting hooks. Errors in template syntax surface during
render. Unsupported templates incur ordinary parsing on each fallback.
Compilation requires an exact str. There is no bytecode or str ABI change.

## Measurements

Five sequential processes pinned to CPUs 1 through 5 on a shared AMD EPYC
9V74, GIL CPython 3.12.16. Process CPU time. Each rendering case verifies
output by comparing the same inputs against an f-string.
The 727 prompt pairs come from the [long Cave route](CAVE.md). The mixed
control uses synthetic strings, a turn integer and a floating-point value
derived from the room number. It exercises Unicode width changes and fixed
precision. All timings exclude gameplay and I/O.

| Output | f-string ns | str.format ns | Hand-written C producer ns | Reusable ns |
| --- | ---: | ---: | ---: | ---: |
| Prompt str | 603 | 526 | 215 | 275 |
| Prompt UTF-8 | 597 | 595 | 271 | 291 |
| Mixed str | 658 | 631 | — | 404 |

The [steady-state summary](weave_summary.csv) reports medians of process
medians from 15 shuffled rounds. All producers use the same Python wrapper
shape. Ratios are paired within each round before taking medians. Relative
to f-strings, the plan delivered 1.96× for str (process range 1.61–2.86×),
2.28× for UTF-8 (1.62–2.44×) and 1.47× for mixed fields (1.37–2.14×).
The native producer took about 86% and 85% of plan time for the two prompt
outputs. Variation was substantial. Ranges describe these runs only.

### How many uses justify compilation?

Building and immediately discarding a prompt plan cost a median 2.53 µs.
Dividing that cost by paired steady-state savings suggests about 10–11
Unicode renders. That estimate proved optimistic in a direct test.

The [reuse sweep](reuse_summary.csv) includes compilation, all calls and
destruction in each batch. It uses direct method calls and inline f-strings
without the steady-state wrappers. Each process ran 11 randomized rounds,
512 batches per case per round with the same sampled inputs for all three
cases at a given length. Numbers above one favor Weave.

| Calls per fresh plan | f-string time / plan time | str.format time / plan time |
| ---: | ---: | ---: |
| 1 | 0.151 | 0.163 |
| 4 | 0.501 | 0.454 |
| 8 | 0.713 | 0.801 |
| 16 | 0.914 | 0.967 |
| 32 | 1.483 | 1.497 |

At 16 calls the results varied in direction. At 32 calls all five process
medians favored the plan against both baselines. This is the first tested
count with that outcome, not an exact threshold or a universal policy.
The two experiments differ in call structure and locality. Use the direct
test for decisions about short-lived templates.

## Reproduce

Follow the [common extension instructions](COMMON.md) and install the
[pinned Adventure wheel](CAVE.md). From a scratch copy of this directory:

```sh
bash common.sh "$V5"
PYTHONMALLOC=debug python3 -X dev test_weave.py
PYTHONMALLOC=debug python3 -X dev test_format_fields.py
export PYTHONHASHSEED=1
for i in 1 2 3 4 5; do
    taskset -c "$i" python3 bench_weave.py "$i" >"weave_$i.csv"
done
for i in 1 2 3 4 5; do
    taskset -c "$i" python3 bench_reuse.py "$i" >"reuse_$i.csv"
done
python3 summarize_weave.py weave_?.csv
python3 bench_reuse.py summary reuse_?.csv
```

The eight new groups passed under the debug allocator and under ASan and
UBSan on the common extension. Coverage includes 10,000 randomized mixed
records, type changes, recursive formatting callbacks, UTF-8 errors,
bad tapes and reference release. The earlier formatting, common, native,
transform, variable, batch, tile, lanes and classes scripts passed under
the debug allocator. Linked v5 objects and the interpreter are uninstrumented.
