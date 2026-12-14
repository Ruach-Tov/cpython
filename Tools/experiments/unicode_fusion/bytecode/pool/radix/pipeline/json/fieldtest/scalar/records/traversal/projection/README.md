# Dictionary projection, integer computation and JSON in one plan

This opt-in experiment builds on [guarded traversal](../README.md) at
98d894f and the existing Tools/experiments/json_segments/decode/multiformat
row VM. Given trusted source, the [frontend](projection.py) recognizes
one ordinary Python comprehension. It keeps the original as fallback.

```python
from projection import compile_source

render, ordinary, plan = compile_source('''
def invoice(rows):
    return json.dumps([{"sku": r["sku"], "total": r["qty"] * r["price"]}
                       for r in rows])
''')
assert render([dict(sku="A", qty=3, price=17)]) == '[{"sku": "A", "total": 51}]'
```

## Execution

* The plan holds three input names, two escaped JSON prefixes and a
  sequence of two-byte instructions. The invoice uses 01 00 01 01 04 00
  05 00. LOAD, LOAD, MUL, SUM use the existing weave.h validator and
  executor. SUM starts with zero for each row. Only exact integers enter
  arithmetic. Addition, subtraction, multiplication and repeated reads
  of the two operands are supported, up to 32 instructions.
* The [binding](project.h) validates the byte program once per invocation.
  It checks the three physical slot guesses independently, resolving any
  displaced name with CPython's exact Unicode lookup. Other keys, values
  and insertion order are irrelevant. This works on combined Unicode
  tables and split instance dictionaries. General tables can invoke
  equality hooks and go through Python.
* During sizing, keep one signed 64-bit result, one 16-bit projected slot
  and an ordinary JSON leaf instruction per row. The second walk reuses
  the escape machinery and writes decimal digits into the final ASCII
  result. No output list, output dictionaries or Python arithmetic
  results are needed on successful native calls. Memory remains linear.
* The projected field accepts exact strings, booleans, None and exact
  integers with at most 64 magnitude bits. The outer container must be
  an exact list or tuple with at most 2^20 rows, each an exact dict.
  Missing keys, unsupported objects, invalid slots or signed arithmetic
  overflow discard the private plan and run the original comprehension.
  This can be expensive for late failures.

This is a trusted-source experiment. compile_source executes its input.
The returned runner takes a positional argument. It assumes standard
JSON bindings and unmodified runtime internals, with guards for common
replacements. It does not reproduce tracing, frame inspection, arbitrary
monkey patches or differences caused by resource exhaustion. It requires
the parent GIL and no-callback constraints. No automatic interpreter-wide
rewrite, free-threaded support or stable ABI is claimed.

## Measurements

Known synthetic workloads. All four builds receive identical function
source. Stock, compiler-only and prior Weave run ordinary Python. Only
the candidate has the private binding. The previous build already uses
Weave for the final dumps. [Pairs](pairs.csv) are ns per operation, two
seeds × six pinned CPUs × twelve paired rounds, rotating randomized order
and checking output digests. [Results](results.csv) and [increment](increment.csv)
take medians of per-CPU median time ratios. Ranges describe variation
on a shared host, not confidence intervals. Setup and input construction
are outside timing.

| Workload | vs previous | vs stock | Previous → candidate traced peak bytes |
|---|---:|---:|---:|
| One invoice | 1.64× | 2.85× | 107 → 85 |
| 32 invoices | 2.25× | 4.19× | 2,083 → 1,483 |
| 256 invoices | 2.63× | 4.83× | 49,959 → 12,143 |
| 2,049 invoices | 2.92× | 4.88× | 532,332 → 101,798 |
| 37 unused fields | 2.54× | 4.51× | 49,959 → 12,143 |
| Alternating key order | 2.62× | 4.66× | 49,959 → 12,143 |
| Repeated operand formula | 2.95× | 4.87× | 50,393 → 12,161 |
| Escaped Unicode | 2.21× | 3.63× | 55,591 → 17,775 |
| Last product overflows | 0.84× | 1.46× | 50,239 → 50,239 |

[Memory](memory.py) is the median peak increase in tracemalloc over
eleven warm calls, including output. This excludes stack, untracked
allocations and reusable objects already allocated before tracing.
[Compilation](compile.txt) cost about 46 µs extra by median paired
difference for this source. At the measured median saving of 36.5 µs
per 256-row call this suggests amortization in about two calls. These
are estimates for this setup, excluding imports. No energy measurements.

## Reproduction

Build the parent trial first. Use the same absolute TREE, STOCK, LAZY
and FIELD paths, and set MULTI to the multiformat directory above.
Run bash reproduce.sh in a clean copy of this directory on Linux x86-64.

[Validation](validate.py) matched stock for 3,708 cases, including signed
limits, malformed inputs, mixed layouts, escaping and fallback. Additional
assertions cover callback order, mutations, invalid programs and JSON
replacement. The parent 201,343 scalar, 12,115 record and 4,800 layout
checks and API tests passed. UBSan covered the combined encoder unit
with Python dev mode. Isolated startup and three subinterpreters passed.
JSON, CSV and tomllib ran 434 tests with five skips and no failures.
