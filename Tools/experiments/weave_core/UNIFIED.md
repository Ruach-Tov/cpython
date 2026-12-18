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
The following section extends these forms to filters, lists, CSV and XML.

Run the [differential tests](integration/check_records.py) and
[warm benchmark](integration/bench_records.py) from the repository root.

```sh
./python -I Tools/experiments/weave_core/integration/check_records.py
./python -I Tools/experiments/weave_core/integration/bench_records.py
./python -I -X weave=on Tools/experiments/weave_core/integration/bench_records.py
```

## Filters, lists and text readers

Rebuild the interpreter and optional package together after updating this branch.
These are ordinary main-script functions. With `-X weave=explain`, each successful
call reports its reader, result shape, expression and predicate.

```python
import csv
import io
from xml.etree import ElementTree as ET

def invoice(text):
    rows = csv.DictReader(io.StringIO(text, newline=''))
    return [(int(r['q']), int(r['q']) * int(r['p'])) for r in rows if int(r['q']) >= 2]

def cost(text):
    rows = ET.fromstring(text).findall('row')
    return sum(int(r.findtext('q')) * int(r.attrib['p']) for r in rows if int(r.findtext('q')) >= 2)

print(invoice('q,p\n1,9\n3,7\n'))
print(cost('<data><row p="9"><q>1</q></row><row p="7"><q>3</q></row></data>'))
```

The results are `[(3, 21)]` and `21`. A single generator sum, zero-initialized
`+=` loop with an optional `if`, or list comprehension can select a scalar or
produce a list of up to 16 fields or arithmetic expressions per tuple. Each
expression reads one field or combines two fields using +, - or *. Tests can
use truth, not, and, or, successive comprehension filters, or comparison to
a signed 64-bit integer literal. A given field must use the same test throughout.
The native reader validates a decision separately from the arithmetic value.
A later duplicate JSON key can reverse a previous decision.

| Input | Recognized form |
|---|---|
| Dictionaries | Exact list or tuple, literal keys on exact dictionaries |
| JSON | Array string passed to json.loads |
| CSV | csv.DictReader over io.StringIO with default dialect and optional newline='' |
| XML | ElementTree module alias, fromstring followed by findall('row') on the root |

CSV and XML fields require explicit int calls. XML accepts findtext, find(...).text,
attrib subscripts and get for direct children or attributes. A name cannot denote
both a child and an attribute in the same plan. The recognizer checks the standard
bindings before dispatch. As with JSON, recognition can import the source module
before the script runs. Keep streams, custom readers and arbitrary callbacks in Python.

The list writer uses the existing numeric output path with a private Python list,
including the exact integer continuation on overflow. Direct dictionary fields
retain their original objects. A declined read discards any partial list and
resumes the original function. Examples include a noninteger operand, a JSON
boolean projected as a field, or a non-ASCII JSON list document. A repeated
bare field in a JSON tuple stays in Python to preserve identity.

### Warm filtered tuple measurements

[Benchmark](integration/bench_filtered.py) · [Per-process medians](integration/filtered.csv)

On this Linux x86-64 GIL build, the same script selected 512 of 1,024 rows
and returned (quantity, quantity × price) tuples. Each process checked its
output before timing seven batches of 50 calls. Each column gives the median
of four process medians in microseconds, with the order below repeated twice.
Input construction, startup and first binding are excluded. Parsing and list
creation are included. These ratios apply to this particular workload.

| Source | Off, µs | On, µs | Off / on |
|---|---:|---:|---:|
| Dictionary | 66.89 | 48.16 | 1.39× |
| JSON | 338.66 | 103.90 | 3.26× |
| CSV | 1,265.49 | 58.49 | 21.64× |
| XML | 1,057.21 | 436.45 | 2.42× |

```sh
bench=Tools/experiments/weave_core/integration/bench_filtered.py
./python -I -X weave=explain "$bench"
for mode in off on on off off on on off; do
    taskset -c 2 ./python -I -X weave="$mode" "$bench"
done
```

Select an available CPU on your machine. The [record tests](integration/check_records.py)
also check all 12 source and destination pairs and 10,080 seeded native comparisons.

### Earlier work

The [shared reader](https://github.com/Ruach-Tov/cpython/commit/6f6e7e6485b214b1c05aafcb6c8054522e2b0c0b)
and [independent decisions](https://github.com/Ruach-Tov/cpython/commit/987ec91a35e8838b31b558b4c7f6a5cba945d32a)
supply the basis for these plans. The separate experiments with
[bounded UTF-8 conversion and borrowed spans](https://github.com/Ruach-Tov/cpython/commit/e32cb05a8a1b29f2711b39edd8284470064a7db6)
and [nested HTML escaping and JSON quoting](https://github.com/Ruach-Tov/cpython/commit/a469402b122aedb47bd424a78a8800c4b38440cc)
address output assembly. The CSV renderer shares the Unicode experiment’s
HTML entity table. It writes the requested output directly in one traversal.

## From CSV to HTML and UTF-8

Rebuild the interpreter and private package together. Save this as a main script
and try it with `./python -I -X weave=explain example.py`.

```python
import csv
import html
import io

def page(doc):
    rows = csv.DictReader(io.StringIO(doc, newline=''))
    return ('<table>' + '\n'.join(
        f'<tr><td>{html.escape(r["name"])}</td><td>{int(r["qty"]) * int(r["price"])}</td></tr>'
        for r in rows if int(r['qty']) >= 16
    ) + '</table>').encode('utf-8')

print(page('name,qty,price\nA&B,16,3\nC,1,5\n'))
```

The result is `b'<table><tr><td>A&amp;B</td><td>48</td></tr></table>'`.
The diagnostic includes `Core csv -> html-utf8`. Omit the final encode to
get Unicode and `Core csv -> html`.

The recognizer accepts a literal separator joining a single generator or list
comprehension of f-strings. Optional literal wrappers surround the join.
Use at least one html.escape call on a literal CSV key, with an optional
literal Boolean quote argument. Numeric fields follow the integer rules above.
Custom formatting, implicit escaping of raw fields, other codecs and arbitrary
callbacks are outside this optimization. Keep using the escaping appropriate
for the output context. Weave reproduces the calls written in the script.

The scanner tracks byte spans in the CSV input. Inside quoted cells it collapses
doubled quotes before applying HTML substitutions. The writer copies clean runs,
emits decimal results and inserts separators only between accepted rows. It
keeps the result private until the scan completes. A declined scan resumes the
original Python body. The fast path skips row dictionaries, per-row strings,
the joined sequence and, for bytes, a full intermediate Unicode document.
Wide products may still allocate Python integers and a decimal string.

### Warm rendering measurements

[Script](integration/bench_html.py) · [Measurements](integration/html.csv) ·
[Differential tests](integration/check_html.py)

On a shared Linux x86-64 GIL build, each call reads 1,024 rows and emits 512
HTML rows as UTF-8. The times are medians of eight process medians per mode.
Each process measures seven batches of 30 warm calls on the same input.
Startup, first binding and fixture preparation are excluded. The two runs
of the sequence below varied appreciably. These are workload-specific ratios.

| Name field | Off, µs | On, µs | Speedup | Peak traced bytes off / on |
|---|---:|---:|---:|---:|
| Plain ASCII | 1,952.31 | 103.62 | 18.84× | 166,775 / 24,954 |
| ASCII with HTML and CSV quotes | 1,967.42 | 144.30 | 13.63× | 203,639 / 37,025 |
| Mixed Unicode | 2,043.17 | 124.11 | 16.46× | 345,431 / 37,281 |

Tracemalloc ran separately for a single call with its result retained. A warm
non-ASCII input can already own a UTF-8 cache. Processes 9–16 also measured a
fresh input. The mixed Unicode peak was then 345,431 bytes off and 106,854
bytes on. ASCII peaks were unchanged. These figures exclude prior allocations
and do not measure process RSS.

```sh
./python -I Tools/experiments/weave_core/integration/check_html.py
bench=Tools/experiments/weave_core/integration/bench_html.py
./python -I -X weave=explain "$bench"
for run in 1 2; do
    for mode in off on on off off on on off; do
        taskset -c 2 ./python -I -X weave="$mode" "$bench"
    done
done
```

## JSON and XML to HTML

The same literal wrappers, separator, f-string, html.escape quote policy and
optional strict UTF-8 encoding now work for JSON and XML. Rebuild the optional
package after updating the branch. Try the [complete examples](integration/bench_sources.py)
as a main script with `-X weave=explain`.

```python
def json_page(doc):
    rows = json.loads(doc)
    return ('<ul>' + '\n'.join(
        f'<li>{html.escape(r["name"])}: {r["q"]*r["price"]}</li>'
        for r in rows if r['q'] >= 16) + '</ul>').encode()

def xml_page(doc):
    rows = ET.fromstring(doc).findall('row')
    return ('<ul>' + '\n'.join(
        f'<li>{html.escape(r.findtext("name"))}: {int(r.attrib["q"])*int(r.findtext("price"))}</li>'
        for r in rows if int(r.attrib['q']) >= 16) + '</ul>').encode()
```

JSON uses the last occurrence of each key. The writer borrows unescaped ASCII
spans and decodes other selected strings before escaping. It can allocate
temporary strings for escapes and non-ASCII documents. XML accepts direct
findtext children and row attributes via attrib or get. The first matching child
wins. The reader copies selected Expat fragments into a reusable UTF-8 buffer
because callbacks borrow their data. Scratch storage scales with selected text
in the largest row. The input document and final result are still resident.

Use distinct XML names for text and arithmetic and for attributes and children.
Mixed content inside selected text, missing required fields and unsupported
values resume ordinary Python. The entire output stays private until parsing
finishes, including when a later syntax error invalidates earlier rows.
No external writes or general HTML parsing are involved.

### Matched warm measurements

Each function renders the same 512 accepted records from 1,024 rows on a
Linux x86-64 GIL build. The XML fixture also supplies the name as an attribute
for the attribute test. Compare modes within each format. Input creation,
startup and first binding are excluded. Each figure is a median of four process
medians in microseconds, each with seven batches of 20 calls. The shared host
showed substantial variation, especially for XML. See the [individual measurements](integration/sources.csv).

| Input | Name | Off, µs | On, µs | Off / on |
|---|---|---:|---:|---:|
| CSV | Plain | 1593.15 | 106.98 | 14.89× |
| JSON | Plain | 694.12 | 255.56 | 2.72× |
| XML | Plain | 1906.88 | 723.84 | 2.63× |
| CSV | Mixed Unicode | 2003.94 | 110.09 | 18.20× |
| JSON | Mixed Unicode | 932.65 | 272.32 | 3.42× |
| XML | Mixed Unicode | 3095.72 | 1697.94 | 1.82× |

```sh
./python -I Tools/experiments/weave_core/integration/check_html.py
bench=Tools/experiments/weave_core/integration/bench_sources.py
./python -I -X weave=explain "$bench"
for mode in off on on off off on on off; do
    taskset -c 2 ./python -I -X weave="$mode" "$bench"
done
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
