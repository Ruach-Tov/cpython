# Weave Core

[Common representation audit](IR_AUDIT.md) compares three computation forms
with a two-form encoding and identifies the obligations shared plans must retain.

[Unified build](UNIFIED.md) runs the script recognizer, record plans and numeric
plans in one interpreter. Start here for a new in-tree build.

[Integration audit](integration/README.md) covers build dependencies, import
order, module isolation and the tests required before unifying the experiments.

[Loop ensemble](LOOPS.md) freezes nine recurrence kernels and a sorting control before the first structural audit.

[Affine recurrences](RECURRENCE.md) carry rounded fixed-point state through a native loop and emit formatted rows.

[Restoration costs](RESTORE.md) separates database access from plan setup and compares SQLite with Berkeley DB.

[Persistent learning](PERSISTENCE.md) tests reuse of proved exact plans across interpreters with an optional SQLite companion store.

[Weave research compendium](../../../Doc/weave/README.md) collects the draft chapters and publication plan.

[Three-way scheduling](TIERS.md) selects direct execution, fused inputs or a proved rewrite for a batch.

[Fused operands](OPERANDS.md) reuses the numbers produced by domain validation.

[Dynamic search costs](COST.md) measures when a batch can amortize equality saturation.

[Bounded equality saturation](EGRAPH.md) explores polynomial forms and measures search amortization.

[Adaptive execution](ADAPTIVE.md) checks a proved alternative when the original plan needs to promote.

[Numeric prover](NUMERIC_PROVER.md) selects guarded exact arithmetic plans using signed zero and decimal divisibility.

[Expression graphs](GRAPH.md) share ordered exact subexpressions and test the limits of factoring.

[Guarded algebra](ALGEBRA.md) eliminates exact arithmetic while retaining field validation and zero checks.

[Progressive division](HANDOFF.md) enters scaled-ratio execution only when a residual denominator survives.

[Variable radix and scaled ratios](RATIO.md) explore exact nonterminating division in a 16-byte slot.

[Native exact decimals](DECIMAL.md) keep short decimal arithmetic in machine integers and resume with rationals when needed.

[Validation demand](VALIDATION.md) carries field obligations back to the four input readers.

[Numeric preservation](NUMERIC.md) adds opt-in rounding policies for compiled numeric expressions.

[Prover v3](PROVER.md) connects field validation, integer arithmetic and text output.

[Arithmetic continuations](PROGRESS.md) preserve completed rows, live operands
and output buffers when signed 64-bit arithmetic overflows.

Compile an integer expression once. Bind the same native program to a
producer and destination independently. [The example](example.py) runs
the full 4 × 4 matrix. [Verification](verify.py) requires object identity
and successful native execution, so neither recompilation per binding nor
Python replay can pass as a native hit in the matrix.

```python
import weave

plan = weave.compile('quantity * price')
export = plan.bind('xml', 'csv')
assert export('<data><row><quantity>4</quantity><price>7</price></row></data>') == 'total\r\n28\r\n'
reduce = plan.bind('dict', 'sum')
assert reduce.program is export.program
assert reduce([dict(price=7, quantity=4)]) == 28
print(weave.explain(export))
```

The disassembler reads the actual instruction bytes and field names.
It describes the selected binding without inspecting input or predicting
a runtime hit.

```text
Required fields  quantity, price
Program  01 00 01 01 04 00 05 00
  00  LOAD quantity
  02  LOAD price
  04  MUL
  06  SUM into a fresh accumulator per row
Guards  required fields present and valid for int64
Row integer  (-85070591730234615856620279821087277056, 85070591730234615865843651857942052864), truth None
Decimal  '-0123456789', length (1, 40), width 1 byte
Producer  XML row elements, direct child text
Destination  CSV with header 'total'
Arithmetic  signed 64-bit with exact integer continuation
On decline  discard private output and replay in Python
```

## What changed

[Core](weave.py) reuses the [multiformat compiler](../json_segments/decode/multiformat/unified/)
and the existing JSON, CSV and matrix writers. The eight bytes describe
the arithmetic. Names, demand states, constants and destination instructions
occupy separate storage. Each binding retains the same native capsule.
The sum destination carries its accumulator across records. The other
three destinations reset it per record. Product specialization and the
general arithmetic interpreter both remain available.

[The bridge](sink.h) lets dictionary traversal and the native ElementTree
event target deliver integer rows to those writers. The dictionary reader
checks only requested keys and rebinds displaced slots. For unconditional
numeric output the exact input length determines capacity before traversal.
That reduced the dictionary-to-array traced peak from 10,453 to 8,785
bytes in this test. The XML target owns private output until parsing
finishes. Failed parses and declined executions discard partial buffers.

This is an opt-in experiment for a dedicated process. The module path
selects experimental versions of _json and _elementtree. The normal
interpreter build, standard imports outside this process and public string
ABI are unchanged. The build still uses private CPython headers and
[stages](prepare.sh) historical patches. It does not require the Pipeline
interpreter. No automatic source inference is involved.

## Contract

* One expression over flat field names, integer zero, addition,
  subtraction and multiplication. Choose an output label with
  `weave.compile(expr, label='total')`. The native path uses checked
  signed 64-bit arithmetic with exact integer promotion. Inputs outside
  the signed 64-bit range can still require Python replay.
* Sources are `dict` (a list or tuple of mappings), `json` (an array of
  objects), `csv` (Excel dialect with a header), or `xml` (direct row
  children of the root, with fields as direct child elements). Serialized
  inputs are complete strings. Use simple names valid for all four
  formats. XML selects the first matching child. JSON and CSV retain
  the last duplicate key or header.
* Destinations are `sum` (Python integer), `json` (array of single-field
  records), `csv` (header and CRLF), and `array` (a writable, contiguous
  native float64 memoryview, suitable for NumPy frombuffer). Binary64
  can lose precision for large integers. Choose an integer destination
  when exactness matters.
* Calling a binding handles native declines by replaying the expression
  in Python with int conversion. The diagnostic `.native(data)` returns
  NotImplemented on decline. Syntax errors may raise directly. Conversion
  failures and missing operands are errors. Replay requires rewindable
  inputs and may redo completed work. No arbitrary callbacks during
  speculative dictionary traversal or free-threaded execution are supported.

## Original v1 measurements

Both workers used the same stock GIL CPython 3.16 development executable
at 061e71b on Linux x86-64. Only the candidate loaded the extensions.
[Ordinary implementations](fixtures.py) use direct dictionary indexing,
json.loads, csv.DictReader or ElementTree.fromstring and ordinary Python
arithmetic, then sum, json.dumps, csv.writer or array('d'). These are
synthetic in-memory workloads, not comparisons with every parser or
optimized hand-written implementation.

| 1,024 rows, speedup vs ordinary Python | Sum | JSON | CSV | Float64 |
|---|---:|---:|---:|---:|
| Dictionaries | 2.69× | 3.91× | 4.68× | 3.06× |
| JSON | 4.33× | 4.13× | 4.82× | 4.11× |
| CSV | 43.51× | 18.28× | 23.68× | 32.91× |
| XML | 2.37× | 2.63× | 2.73× | 2.43× |

[Results](results.csv) include the one-row controls. Dictionary sum
(0.776×) and dictionary array (0.838×) regressed on single rows.
[Timing](bench.py) excludes compilation, binding, imports, I/O and fixture
creation. Each worker is warmed and calibrated separately. Eight paired
rounds on each of four pinned logical CPUs alternate execution order
within randomized pairs. Each batch checks its last output digest.
Reported ratios are medians of per-CPU median paired process CPU ratios.
Min and max are CPU extrema on a shared host, not confidence intervals.
[Pairs](pairs.csv) retain rounded ns per call. A second [Pipeline run](pipeline-results.csv)
used the patched interpreter for the candidate and the same stock baseline.
[Pipeline pairs](pipeline-pairs.csv) are separate.

[Traced peak bytes](memory.csv) include output above resident plans and
inputs, median of nine warmed 1,024-row calls. Zero indicates no incremental
traced peak. Native stack storage, untracked allocations and process RSS
are outside this measure. [Earlier growth policy](growth.csv) is retained
for comparison. Energy was not measured.

## Reproduce

Use a clean worktree for the experiment, GCC, patch, Bash and a separate
in-tree stock GIL build at 061e71b. The system python3 needs NumPy for
the independent array oracle. Run from this directory on a host with
CPUs 1–4 available.

```bash
export W=/absolute/path/to/stock/python
export STOCK="$W"
bash build.sh
PYTHONPATH=clean "$W" example.py
bash check.sh
python3 bench.py >results.csv
python3 memory.py >memory.csv
```

The checks passed on stock and Pipeline builds. Two formulas × 104
fixtures × 16 bindings gave 3,328 native comparisons. Separate checks
cover ownership, overflow, errors, reordered and shared keys, duplicate
fields and callback behavior. The core checks also passed with ASan
and UBSan on the extensions, with leak detection disabled. The inherited
suites compared 1,600 text outputs and 480 matrices (153,600 elements).
JSON, CSV and ElementTree ran 959 tests with 18 skips and no failures.
