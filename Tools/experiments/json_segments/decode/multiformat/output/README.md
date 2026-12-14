# Weave output programs

This opt-in experiment extends [transduction v1](../continuations/README.md).
One logical projection can read CSV or JSON and produce CSV or JSON.
The producer supplies validated spans and numeric values. The destination
determines quoting, separators and framing. This is an explicit API for
complete strings. It does not change the default Python compiler or csv module.

```python
from transduce import project

features = project(
    ('sample', 'text', 'id'),
    ('net', 'int', 'units * price - discount'),
    ('label', 'int', 'target'),
    where='active and not hold',
)
export = features.bind('csv', 'csv')
doc = 'id,units,price,discount,target,active,hold\n"a,b",3,7,1,0,1,0\n'
assert export(doc) == 'sample,net,label\r\n"a,b",20,0\r\n'
assert features.bind('csv', 'json')(doc) == '[{"sample": "a,b", "net": 20, "label": 0}]'
```

## Contract

- CSV uses the standard Excel dialect, a header on input, minimal quoting,
  doubled quotes and CRLF output. Pass `header=False` to omit the output header.
  The single empty field in a one-column row must be quoted. The reference
  uses DictReader and writer over StringIO with newline translation disabled.
- JSON uses an array of records and default dumps settings. The last occurrence
  of a duplicate key wins. Output labels must be distinct.
- Text columns select direct keys. For CSV decimal features this preserves
  spelling, including negative zero, trailing zeros, exponent notation and
  missing cells represented by empty strings. No floating-point conversion
  or numerical normalization takes place. A JSON value outside the string
  fast path goes through the reference implementation.
- Integer expressions support names, zero, addition, subtraction and
  multiplication. Predicates support names, and, or and not. Numeric and
  predicate fields use Python int conversion in the reference. Predicates
  therefore expect integer-like inputs. Use `aliases={'x': 'physical name'}`
  for numeric field names that are not identifiers.
- One shared row predicate, up to 32 unique text keys, 32 numeric or test
  fields, 16 distinct expressions and 48 columns. Repeated formulas
  share a result slot. Text-only projections need no numeric input.
- Unsupported conversions, irregular records and integer overflow can
  replay through Python. A failed native attempt discards its private buffer.
  Input and output must fit in memory. No streaming sink, custom dialects,
  floating-point arithmetic, XML binding or automatic lowering of user
  CSV loops is included here.

## Execution

[The compiler](transduce.py) builds a constant pool, a text-key table and a
sequence of two-byte instructions. The first three constants frame the
document, separate records and finish the document. The [native writer](output.h)
validates each instruction before interpreting it.

| Opcode | Operand | Action |
|---|---|---|
| LITERAL | Constant index | Emit punctuation or a pre-escaped key |
| DECIMAL | Arithmetic output | Write signed decimal digits |
| CSV_TEXT | Span slot | Write an Excel CSV cell |
| JSON_TEXT | Span slot | Write a JSON string |
| CSV_SINGLE | Span slot | Apply the single-column empty-cell rule |

The row program is identical for either input when targeting the same
destination. CSV-to-CSV can reuse the doubled quotes in a validated cell.
JSON-to-CSV can copy an unescaped ASCII token's interior and retain its
quotes when a comma requires them. Other cases decode text as needed.
Spans borrow the document only during the call. The shared reducer checks
required inputs before emission. The older specialized JSON frontend is
still available for comparison.

## Measurements

Each synthetic document has 1,000 rows. [The six-column export](verify_output.py)
selects rows, copies two text columns, computes net and emits it twice,
and emits units and a target. [Ordinary Python](reference.py) uses
DictReader or json.loads followed by csv.writer or json.dumps.
The last column uses csv.reader with positional indices on the same task.

| Input shape | CSV → CSV | CSV → JSON | JSON → CSV | JSON → JSON | CSV → CSV vs positional |
|---|---:|---:|---:|---:|---:|
| 8 fields, all selected | 9.82× | 9.64× | 3.30× | 4.37× | 4.98× |
| 40 fields, 10% selected | 21.60× | 18.74× | 2.66× | 2.71× | 14.68× |
| 40 fields, all selected, quoted multiline Unicode | 13.97× | 8.71× | 2.65× | 2.90× | 12.79× |

The 40-field selective CSV export gave a 12.68–18.70× range of per-CPU
medians against positional reading. Peak traced allocations were 1,437,125
bytes for positional reading and 3,242 bytes for Weave. The Python paths
create StringIO from the input. Weave reads the original string directly.
Separate single-call tracemalloc runs exclude prebuilt documents and plans.
UTF-8 caches can already be warm. These figures do not measure RSS or energy.

[The matrix control](matrix.py) instead selects 16 decimal text features and
one label from 40 shuffled columns against positional csv.reader and writer.
It checks exact CSV equality, including empty fields and unusual numeric spellings.

| Predicate position | Selected | Speedup | CPU range |
|---|---:|---:|---:|
| First | 10% | 7.07× | 5.41–8.14× |
| Last | 10% | 5.48× | 5.09–7.83× |
| First | 100% | 4.47× | 4.02–5.22× |
| Last | 100% | 3.88× | 3.58–4.75× |

Times are process CPU time on one shared Linux x86-64 host with the same
experimental GIL CPython 3.16 and JSON extension on both paths. Ratios are
ordinary time divided by compiled time. We randomized order in 16 pairs
per CPU on CPUs 1–5 and report the median of those five medians.
Ranges show observed variation, not confidence intervals. Timed cases
all ran natively. No disk I/O, model training or dataframe library was timed.

[Results](results.csv) · [Pairs](times.csv) · [Positional results](reader.csv) ·
[Positional pairs](reader-times.csv) · [Matrix pairs](matrix-times.csv)

## Reproduction

Build the parent continuations experiment with its prerequisites first.
Export W as the absolute path to the GIL Pipeline interpreter. Run here.

```sh
sh build.sh
sh check.sh
. ./env.sh
"$W" -P benchmark.py >times.csv 2>results.csv
"$W" -P benchmark.py --positional >reader-times.csv 2>reader.csv
"$W" -P matrix.py >matrix-times.csv
```

The build applies [output.patch](output.patch) to generated parent sources,
including a separate copy of the parent CSV traversal for output.
The new private capsule has its own version. The isolated Python 3.12
reference supplied 1,600 comparisons across all four paths. Both optimized
and ASan/UBSan extension builds passed those native checks and the earlier
differential suites. Leak detection was disabled. The standard JSON, CSV
and ElementTree suites ran 959 tests with 18 skips and no failures.
