# Deriving a guarded character renderer from Python methods

The [prior adapter](../README.md) knew the field names, glyph range, property
implementations and color function of one library. Here the caller supplies
a method and a candidate cell class. The [compiler](derive.py) and
[executor](plan.c) have no library imports, hashes, field names or character
bases specific to that example. This is a restricted, explicitly invoked
compiler for trusted Python source. It does not change normal imports.

```python
from derive import compile_renderer
from examples import Board, Tile
render = compile_renderer(Board, 'display', Tile)
assert render(Board([[Tile(0), Tile(1)], [Tile(2), Tile(3)]])) == 'AB|CD'
print(render.__weave_plan__)
```

The supplied cell class is a speculation. The executor checks every cell.
Compilation returns the original method for unsupported source shapes.
The experimental generated function accepts the original parameter names
and defaults. Keep and reuse it. Installation by assigning the method is
explicit and done only in the benchmark workers.

## How it works

1. Recompile source files without executing them and compare code objects
   to the live functions. Match a separator parameter joining a generator
   of empty-string joins of map(str, row), in forward or reversed order.
2. Follow the candidate type's __str__ through simple property reads and
   an optional branch whose false arm computes a character. An exact None
   field proves the false arm. Recognize chr(integer constant + field) in
   either operand order.
3. For an optional wrapping function, require an initial branch testing
   its keyword parameters for None and returning the original argument.
   Derive the guarded fields from the calls. Check the call signature
   including ** expansion. Reject duplicates, missing arguments or unknown
   keys, even if the body would immediately return its argument.
4. Build a tuple holding the expected type, ordered slot names, base,
   iteration direction, and allowed options. The first slot supplies the
   offset. Intermediate slots must contain None. If present, the last
   slot provides the exact keyword dict. Resolve offsets against the
   current type before walking the grid. Reject negative offsets or those
   crossing the base's canonical Unicode storage class. Widen for separators.
   Emit directly into one final Unicode allocation.
5. On a failed guard discard any partial result and use the original method.
   A successful walk does not invoke Python cell methods or helper calls.

| Example | Offset | Base | Required None | Other checks |
| --- | --- | --- | --- | --- |
| Plotille | _dots | 0x2800 | fg, bg, _marker | reversed rows, _color_kwargs |
| Letter board | rank | 65 | none | forward rows |
| Emoji board | index | 0x1F600 | left, right | forward rows, settings |

Assume stable, trusted modules and exact builtins. The analysis is a
prototype, not a general proof of Python equivalence. The runtime rechecks
function code, defaults, property bindings, global lookups, simple class
layout and exceptional cell shapes. It assumes no concurrent mutation,
unusual descriptors, modified builtins, instrumentation, auditing or
observable dependence on object lifetimes or frame layout. Source must
be available. The extension uses private CPython 3.16 GIL internals,
exact rectangular lists and at most 16 fields. No stable ABI guarantee.

## Measurements

The [first sweep](summary.csv) and [repeat](repeat/summary.csv) use
the [prior protocol](../README.md) with three implementations on the
same Weave Pipeline executable. The baseline uses original Plotille,
manual uses the previous direct path, and generated uses this compiler.
All captured native renders matched, as did the frozen full-frame hash.
16 frames are measured per plot or captured canvas batch. The two sweeps
used opposite CPU order. Each CPU ran 12 matched rounds, twice in each
order. Aggregate ratios are medians of per-CPU medians. Extrema describe
CPU variation. The shared machine was noisy. Summaries include separate
time medians and allocation traffic per frame. Compilation is excluded.

| Generated vs original | First | Repeat |
| --- | ---: | ---: |
| Whole plot, including encoding | 1.438x | 1.396x |
| Previously populated canvases | 10.21x | 12.26x |
| Blank 64 by 20 | 26.79x | 28.73x |
| Dense 64 by 20 | 30.32x | 27.40x |

Manual wins on isolated canvases. Generated/manual throughput ratios
were 0.756 and 0.880 there, and 0.965 and 1.000 on the full plot.
Small inputs and late guard misses can lose. A standalone blank canvas
still takes one 2,656-byte allocation. The captured batch's collecting
list accounts for another 0.1875 requests per frame.

[Setup](setup.csv) is a separate single-CPU check, median of eleven
fresh compilations with warm files and imports excluded. About 36 ms
for Plotille is consequential. At the observed blank-canvas savings
of about 0.685 ms, roughly 53 such renders recover setup. This is not
a break-even estimate for a complete application. Both additional
examples also produced one allocation per successful render.

## Replay

Use the parent build and dependencies, rebuild the parent extension
for the manual comparison and add its directory to PYTHONPATH. From here

```bash
set -e
export W="$PIPELINE" WEAVE_MODE=indexed PYTHONHASHSEED=1 CACHES="$(mktemp -d)"
export PYTHONPATH="$PWD/..:$PYTHONPATH"
bash build.sh
"$W" -X pycache_prefix="$CACHES/w" -X dev test_compiler.py
taskset -c 4 "$W" -X pycache_prefix="$CACHES/w" setup_cost.py > setup.csv
for cpu in 1 2 3 4 5; do "$W" -X pycache_prefix="$CACHES/w" bench.py "$cpu" > "cpu-$cpu.csv"; done
"$W" -X pycache_prefix="$CACHES/w" bench.py > summary.csv
cd repeat
for cpu in 5 4 3 2 1; do "$W" -X pycache_prefix="$CACHES/w" ../bench.py "$cpu" > "cpu-$cpu.csv"; done
"$W" -X pycache_prefix="$CACHES/w" ../bench.py > summary.csv
```

Five test groups passed under development mode and with ASan and UBSan
on the new extension alone, leak detection disabled.
