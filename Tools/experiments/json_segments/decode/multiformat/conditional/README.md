# Conditional demand

A shared record predicate can withdraw demand for every reduction on a
rejected row. This opt-in experiment extends the [unified machine](../unified/README.md).
The [ordinary functions](examples.py) model a filtered sum of products.
The [guarded loader](lower.py) pools the same native program across JSON,
CSV, XML child and XML attribute versions. Unrecognized syntax stays in
Python. The explicit API also supports nested fields and multiple totals.

```python
from unified import compile_plan

plan = compile_plan(
    dict(price=('order', 'price'), qty=('order', 'qty'), active=('active',)),
    'price*qty', 'qty', where='active',
)
read = plan.json()
assert read('[{"active":false},{"active":true,"order":{"price":7,"qty":3}}]') == (21, 3)
assert read('[{"active":false,"order":{"price":7,"qty":3},"active":true}]') == (21, 3)
```

## What changes during a record

The compiler emits the reductions first, then resolves the predicate to
an existing or new slot. The arithmetic instructions stay unchanged. The
predicate is checked before demanding all operands or doing arithmetic.
Unsupported predicates trigger replay. The explicit reference reads the
predicate first too, so a missing price on an inactive record is harmless.

The [implementation](conditional.patch) preserves the producer's semantics.

- **JSON** accepts native booleans and bounded integers. False can be
  reversed by a later duplicate. Until the record closes, a numeric operand
  after false can be represented by its source offset and length. The
  scanner validates the token and delays conversion of up to 18 digits.
  A later replacement of an object clears all its old descendant values
  and spans. Only spans still demanded at close are converted. Numbers
  preceding the predicate are captured during validation. Input offsets
  are local to the scan. Malformed JSON and integer digit limits still apply.
- **CSV** binds the last matching header, then tracks cells preceding the
  predicate by UTF-8 offset and length. When inactive, later cells still
  undergo CSV scanning and field limit checks. After 16 consecutive accepted
  records, the reader converts eagerly until a rejection restores deferral.
  This experimental heuristic resets with each document. A conversion
  failure leaves the operand missing until the filter settles the row.
- **XML** follows first-match semantics. Once a false predicate is known,
  the target stops matching later fields in the record. Expat still validates
  the whole document. Earlier numeric fields were already processed
  because Expat's text callbacks can have short-lived, fragmented buffers.

CSV and XML predicates use integer truth, including zero for the string
"0" after conversion. JSON uses the decoded value's truth on replay.
One predicate gates all outputs. The trusted module loader recognizes a
single additional field test in the previous two-input sum syntax. Broader
Boolean expressions and independently filtered outputs are outside this build.

## How much work disappeared?

[Separate instrumented build](counts.csv), 500 records with eight numeric
operands each, 50 accepted. All variants reduced 50 records and rejected 450.

| Producer | Predicate position | Non-predicate integers stored | Spans saved | Spans resumed |
| --- | --- | ---: | ---: | ---: |
| JSON | first | 400 | 3,600 | 0 |
| CSV | first | 400 | 0 | 0 |
| XML | first | 400 | 0 | 0 |
| JSON | last | 4,000 | 0 | 0 |
| CSV | last | 400 | 4,000 | 400 |
| XML | last | 4,000 | 0 | 0 |

A separate JSON reversal check saved eight spans, resumed all eight and
returned 100. Counts describe writes to numeric slots and span handling,
not allocations, bytes read or energy.

## Timings

[First sweep](summary-31.csv) and [repeat](summary-79.csv) compare early
withdrawal to the same compiled filter with `withdraw=False`. The control
captures operands eagerly and skips arithmetic on rejected records.
All timed documents contain valid numeric operands. Both paths must return
the correct native answer before timing. Each row computes four products
and their sum. Ratios above one favor early withdrawal.

| Producer | First, 10% accepted | Last, 10% accepted | Last, 100% accepted |
| --- | ---: | ---: | ---: |
| JSON | 1.025× / 1.035× | 0.986× / 0.950× | 0.959× / 0.993× |
| CSV | 1.568× / 1.529× | 1.454× / 1.450× | 0.944× / 0.955× |
| XML | 1.194× / 1.177× | 0.970× / 0.989× | 1.033× / 0.960× |

The clearest gain is CSV with frequent rejection, even with the flag last.
JSON gains are small relative to timing variation. A late predicate provides
little opportunity in XML. Dense acceptance can regress. A previous CSV
version always saved preceding spans. Its all-accepted, predicate-last
ratios were 0.846× and 0.887×. With the heuristic only 128 of 4,000 cells
were saved and resumed. These are separate runs, not a paired comparison
between builds. The 16-row window is a trial choice, not a tuned optimum.

Each sweep uses five pinned CPUs with 16 randomized paired rounds per CPU
and one document per process CPU timing. Each cell reports both medians
of per-CPU median ratios. CSV low and high columns are CPU extrema, not
confidence intervals. The python column uses an ordinary single-parse
library reader in the same experimental interpreter. Input creation and
binding are excluded. [Raw 31](times-31.csv), [raw 79](times-79.csv),
[earlier 31](fixed-31.csv) and [earlier 79](fixed-79.csv) include the
0%, 10%, 50% and 100% acceptance cases.

## Reproduction

Build the preceding unified experiment and its prerequisites. Keep W set
to the GIL Pipeline interpreter's absolute path. Run here on CPUs 1–5.

```sh
sh build.sh
sh check.sh
sh run.sh
sh counts.sh
```

The build patches local copies and uses its own capsule version. The
counter build changes the private result shape and is for counts.py only.
[Tests](verify_filter.py) cover duplicate and escaped keys, nested
replacement, malformed ignored fields, overflow, late predicates, aliases,
field limits, fallback, program identity and ordinary function execution.
