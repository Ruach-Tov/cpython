# One demand program, three input producers

This opt-in CPython 3.16 experiment separates logical paths and integer
reductions from the input reader. [The example](example.py) compiles once
and passes the same native program capsule to all three bindings.

```python
from unified import compile_plan

plan = compile_plan(
    dict(price=('order', 'price'), qty=('order', 'qty'), tax=('tax',)),
    'price*qty+tax', 'price*price', 'qty-tax',
)
read_json = plan.json()
read_csv = plan.csv()
read_xml = plan.xml(attributes=[('tax',)])

assert read_json('[{"order":{"price":7,"qty":3},"tax":2}]') == (23, 49, 1)
assert read_csv('order.price,order.qty,tax\n7,3,2\n') == (23, 49, 1)
assert read_xml('<r><row tax="2"><order><price>7</price><qty>3</qty></order></row></r>') == (23, 49, 1)
```

The example tests the native results and program identity independently
of Python replay. [The guarded loader](lower.py) also pools programs for
the four unmodified [earlier examples](../examples.py). This frontend
retains the earlier two-field syntax and original function bodies.
Use the explicit API above for nested paths and multiple outputs.

## The boundary

[Compilation](unified.py) assigns slots by first use, collapses identical
paths and leaves unused declarations out. Each edge is a parent index, a
literal name and an optional destination slot. The [native compiler](unified.c)
validates prefix links, operand coverage and stack effects before execution.
The [shared machine](machine.h) owns the representation, seen mask, checked
integer arithmetic and reduction logic. Each invocation has its own row
state. Program storage holds strong references to selector names. The
shared sum-of-products shortcut recognizes the original eight-byte program.

- [JSON](scanner.patch) follows logical paths through objects in a root
  array. A later duplicate replaces the entire earlier subtree, so its
  descendant slots are cleared before capture. Only root transitions are
  cached with verified key hits. Nested keys depend on their parent state.
- [CSV](csv_rows.h) resolves paths to dotted headers or explicit names
  supplied through `columns={('order', 'price'): 'unit_price'}`. The last
  matching header wins. Dense leading columns index slots directly.
  Sparse projections follow sorted column positions. Distinct logical
  paths must map to distinct header names.
- XML binds the record name and attribute mask separately. It uses the
  existing native Expat callbacks, matches the first complete path and
  skips satisfied subtrees. A selected attribute must be a leaf. Names
  use ElementTree's expanded spelling.

All producers consume complete exact str documents. Native execution
targets bounded integers, with Python replay for unsupported values,
missing operands or overflow. JSON preserves decoded value types on replay.
CSV and XML convert selected values with int. The explicit XML reference
uses first complete path semantics. Limits are 255 transitions, 32 fields,
16 outputs and 256 two-byte words. The native representation is private
to this matched build. No change to ordinary imports is required by the
existing interpreter. Streaming, predicates and arbitrary Python calls are
outside this experiment.

## Measurements

The nested cases run the same program on 512 records with three outputs.
Each reference reads the document once and shares converted values across
all three totals. CSV uses DictReader, XML uses ElementTree and JSON uses
json.loads in the same experimental interpreter. These ratios measure
the explicit bindings against ordinary library calls, not an independent
stock build. Each cell contains two separate sweep medians.

| Producer | No unused fields | 38 unused fields |
| --- | ---: | ---: |
| JSON | 2.55× / 2.59× | 1.60× / 1.72× |
| CSV | 43.44× / 46.18× | 40.07× / 42.88× |
| XML | 2.78× / 2.81× | 3.08× / 2.95× |

The flat controls compare with the previous specialized native paths.
Values below one indicate lower throughput for the shared machine.

| Producer | 2,048 × 2 | 256 × 40 |
| --- | ---: | ---: |
| JSON | 1.071× / 1.038× | 1.032× / 0.977× |
| CSV | 0.972× / 0.926× | 0.925× / 0.963× |
| XML attributes | 0.905× / 1.035× | 1.228× / 0.952× |
| XML children | 0.986× / 0.958× | 0.960× / 1.012× |

Keep the earlier fast paths available. CSV stayed slower on the flat
controls, and several other CPU ranges straddled parity. The shared API
also returns a tuple for a single result where the earlier API returned
a scalar. The broad XML attribute variation warrants caution.

Five pinned CPUs each ran 16 randomized paired rounds with two calls per
process CPU timing. Ratios are medians of per-CPU median reference time
divided by demand time. Low and high are CPU extrema, not confidence
intervals. Binding and input generation are excluded. The memory columns
count warmed Python MEM/OBJ requests. A zero can reflect object reuse.
Energy and peak memory were not measured.

- [Initial 31](initial-31.csv) and [79](initial-79.csv) preceded the
  shared product shortcut and JSON root-transition cache.
- [Full 31](summary-31.csv) and [79](summary-79.csv) include those changes
  ([raw 31](times-31.csv), [raw 79](times-79.csv)).
- [CSV 31](dense-31.csv) and [79](dense-79.csv) supersede the full sweep's
  CSV rows after adding dense column lookup ([raw 31](csv-31.csv),
  [raw 79](csv-79.csv)). After timing, the binding guard was tightened
  for nonstandard Excel dialects.

## Reproduction

Build the [events experiment](../events/README.md) and its prerequisites
including the parent scanner first. Set W to the absolute GIL Pipeline
interpreter path. Run from this directory with CPUs 1 through 5 available.

```sh
sh build.sh
. ./env.sh
"$W" example.py
sh check.sh
sh run.sh
sh csv_sweep.sh
```

The current full sweep uses the final CSV adapter too. The build patches
a local copy of the preceding JSON scanner. [Verification](verify_shared.py)
covers cross-format equivalence, duplicate keys and headers, nested state,
escaped names, malformed ignored inputs, limits, namespaces, fallback,
compiler pooling and lifetime. Sanitizers instrument the two new extensions.
