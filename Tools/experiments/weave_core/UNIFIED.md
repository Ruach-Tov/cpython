# Running Weave Core and automatic recognition together

This optional build targets a Linux in-tree CPython 3.16 GIL build on this
branch. Run these commands from the repository root after `make`. It requires
Bash, GNU patch, GNU mv and a compatible C compiler.

```sh
bash Tools/experiments/weave_core/build_unified.sh
./python -I -B Tools/experiments/weave_core/integration/check_unified.py --verify
./python -I Tools/experiments/weave_core/integration/bench_unified.py
```

The script builds a fresh `_weave_core` package under the directory named by
`pybuilddir.txt`. Move that package aside to rebuild or disable it. Rebuild
after editing sources. No installation outside the tree is provided.
For a scratch build pass a new output directory to the build script and
the same path to `check_unified.py --directory`.

## Try it

Save the following as `example.py` and run `./python -I -X weave=explain example.py`.

```python
from _weave import core

def distance(xs):
    return sum((x - y)**2 for x in xs for y in xs)

total = core.compile("q*p").bind("json", "sum")
print(total('[{"q":3,"p":4}]'))
ratio = core.compile_numeric("float(x)/float(y)", policy="exact",
                             destination="rational")
print(ratio({"x": "1", "y": "3"}))
print(distance(list(range(256))))
```

Standard output is `12`, `1/3` and `715816960` on separate lines. Explanations
on stderr cover the explicit record call and automatic reduction. Use
`core.explain(total)` or `core.explain(ratio)` to inspect plans without input.
Use `-X weave=on` for quiet script recognition. Without a switch, explicit
calls still work. Exact arithmetic requires an explicit policy here.

## What the build shares

The lazy entry point in `Lib/_weave/core.py` exposes record and numeric plans.
The record plan can bind to dict rows, JSON, CSV or XML and return an integer
sum, JSON, CSV or a float64 memoryview. Its callable binding supports replay
in Python. Use `.native(data)` to test the native path alone. Numeric plans
have their own interpreter and optional native decimal module on compilers
with 128-bit integers. Inspecting a numeric plan leaves the record engine unloaded.

The private package uses relative imports. Its scanner and parser derive from
the branch's two CPython source files via `backend/scanner.diff` and
`backend/parser.diff` applied in temporary storage with zero fuzz. Review
both overlays when updating CPython. The other backend sources are maintained
directly. The build does not replay the historical experiment chain.
The public modules retain their names and identities. The private XML parser
raises the public ElementTree ParseError directly.

Free-threaded builds, subinterpreters, packaging for distribution,
the historical JSON encoder and experimental
formatting bytecodes are outside this step. The compilers still use separate
internal programs. Keep using the historical builds to reproduce their results.

## Automatic record sums

With the optional package built, run a main script under `-X weave=on` or
`-X weave=explain`. The [original JSON inference experiment](../json_segments/decode/infer/README.md)
used an import hook. The unified interpreter can now run its total and prices
examples directly in a script, alongside loops over dictionaries.

```python
import json

def total(document):
    return sum(row['price'] * row['quantity'] for row in json.loads(document))

def subtotal(rows):
    n = 0
    for row in rows:
        n += row['price'] * row['quantity']
    return n

rows = [{"price": 7, "quantity": 3}]
print(total(json.dumps(rows)), subtotal(rows))
```

Both return 21. Explain mode reports `Core json -> sum | inferred price*quantity`
and `Core dict -> sum | inferred price*quantity`. The plan binds on first use.
A plausible candidate can load the AST machinery at startup, and JSON recognition
imports json before the script runs. Measure cold starts separately.

The recognizer accepts plain one-argument top-level functions, a single literal
field or two fields combined by +, - or *, and an optional local for the source.
Keys must be ASCII Python identifiers excluding keywords. Inputs are exact lists
or tuples of dictionaries, or a JSON array string passed to json.loads.
Use trusted scripts with standard modules and stable inputs. When native reading
declines, the original function runs without Core's explicit int conversion.
Filters, projection lists, CSV and XML loops remain outside this recognizer.

Run the [differential tests](integration/check_records.py) and
[warm benchmark](integration/bench_records.py) from the repository root.

```sh
./python -I Tools/experiments/weave_core/integration/check_records.py
./python -I Tools/experiments/weave_core/integration/bench_records.py
./python -I -X weave=on Tools/experiments/weave_core/integration/bench_records.py
```

## Integration measurements

The [original audit](integration/README.md) saw 126 of 192 native calls succeed.
The new package passed 192 of 192 using the same two-row example across 16
bindings, four preload configurations and three modes. The isolated processes
also check XML errors, exact fractions, overflow replay, recognition and
fallback. Only the optional six legacy verification scripts use temporary
short-name aliases in child processes.

Two Linux x86-64 runs on a shared host used the same interpreter with the
package present. The idle script checks that Core stays unloaded. Each run
alternated launch order for 62 pairs after four warmups.

| Measurement | First run | Second run |
|---|---:|---:|
| Median idle ms, default / on | 30.15 / 27.65 | 19.82 / 20.21 |
| Paired median change in ms (middle 50%) | −3.08 (−12.22 to +8.35) | −0.05 (−3.24 to +8.27) |
| Python sum / bound call, µs | 127.53 / 42.74 | 127.69 / 32.15 |
| First record binding peak traced bytes | 2,404,196 | 2,802,013 |

The startup data cannot resolve a small overhead. Warm times are medians of
11 batches of 500 calls on 1,024 prebuilt dictionaries. Both compute the
same sum of products. Plan setup and input construction are excluded.
Tracemalloc starts separately for each phase. Peak traced memory excludes
earlier allocations and is not process RSS. Bytecode cache state can shift
import work between phases. No energy measurements were made.
