# Weave validation demand

A field can matter even when its numeric value does not. The compiler
keeps its place in the demand automaton. On an eligible native row the
producer can mark that field present and valid without constructing an
integer operand.

```python
import weave
from field_demand import CHECK_ONLY, READ_VALUE, KEEP_TEXT

p = weave.compile('quantity + (price - price)')
assert p.proof.demands == (READ_VALUE, CHECK_ONLY)
assert p.bind('json','sum')('[{"quantity":4,"price":7}]') == 4
# Omitting price still raises KeyError during replay.

s = weave.compile_numeric('str(float(price))', policy='preserve')
assert s.demand == KEEP_TEXT
assert s({'price':'1.2300'}) == '1.2300'
```

## Routing an obligation

[Field demands](field_demand.py) combine validation, value and spelling
bits. The integer compiler emits CHECK for validation alone. The native
validator derives a mask from CHECK and subtracts every LOAD. Conditional
and multiple-output plans keep the previous value path. The mask changes
how a producer supplies a slot, never whether the field must be present.
The existing numeric reference compiler uses the same obligations to
select spelling transport. Its implementation remains separate from the
native integer scanner.

- Dictionaries check exact Python integers against the signed 64-bit
  boundary by inspecting their existing limbs. Values needed by arithmetic
  use a direct compact-integer read where possible.
- CSV checks optional sign and ASCII digits. For 19 digits, a lexical
  comparison enforces the asymmetric signed limits.
- XML retains the first difference against the limit across character
  callbacks. Only 19-digit tokens need the comparison result.
- JSON consumes simple one-byte integer tokens directly when followed by
  a comma or closing brace. Other cases use the existing grammar. Duplicate
  keys clear previous state. Output plans without source spellings also
  skip source-span bookkeeping.

[Producer checks](validation.h) · [Simple JSON tokens](simple_integer.h) ·
[Integration patch](validation.patch) · [Dictionary reader](sink.h)

Unsupported syntax and out-of-range inputs can still require replay.
Fallback uses the original expression. Existing Python conversions,
including errors and integer digit limits, remain observable. The producer
may still scan the whole token. No claim about avoiding source reads follows
from eliminating integer construction.

## Evidence

[Audit tests](verify_validation.py) measure validation-only slot deliveries
and value stores at the producer boundary. For each of 16 source/destination
pairs the audit observed the following counts on 1,024 records.

| Expression | Validation only | Integer values delivered |
|---|---:|---:|
| q × p | 0 | 2,048 |
| q + (p − p) | 1,024 | 1,024 |
| q × p − p × q | 2,048 | 0 |

The audit counts slot deliveries, not processor instructions. Tests also
cover 3,000 seeded JSON tokens, Unicode storage widths, malformed numbers,
duplicate fields, split XML text, range boundaries, spelling and replay.
The audit and sanitizer builds run the same validation suite.

## Measurements

Baseline [d31c7a2](https://github.com/Ruach-Tov/cpython/commit/d31c7a2f813e927fa06e2fcd51213ad156885756)
already eliminated canceled arithmetic. These ratios include the additional
compact dictionary reads and direct JSON path, including in the control.
They measure the full change. They do not isolate the cost of conversion.

| Workload | First | Repeat |
|---|---:|---:|
| Product control | 1.071× | 1.056× |
| Full cancellation | 1.125× | 1.123× |
| Wide cancellation | 1.143× | 1.139× |
| Partial cancellation | 1.086× | 1.087× |

Wide cancellation to a sum measured 1.479× and 1.452× on dictionaries,
1.252× and 1.229× on JSON, and 1.221× and 1.118× on CSV. XML was closer
to parity, averaging 0.972× and 0.988× across wide destinations. The CSV
product control averaged 0.980× and 0.955× across its four destinations.
These last two are open performance issues.

The wide case uses q and p equal to 10¹². All batches contain 1,024 rows.
The two sweeps used separate warmed workers on the same GIL CPython 3.16
build, eight paired rounds per CPU on four CPUs, alternating order with
randomized starting worker. Each cell is the geometric mean across 16
bindings of median per-CPU median paired time ratios, baseline divided by
candidate. Ratios above one favor this change. Inputs, compilation and
binding are outside process CPU timing. Min and max in the CSV files show
variation across CPU medians. These synthetic results do not measure energy.

[First sweep](validation.csv) · [Pairs](validation-pairs.csv) ·
[Repeat](repeat/validation.csv) · [Repeat pairs](repeat/validation-pairs.csv)

Build both revisions following [README](README.md) with W exported.
In the current weave_core directory run the following commands with BASE
pointing to the earlier clean extension directory.

```bash
export BASE=/absolute/path/to/previous/Tools/experiments/weave_core/clean
cp "$BASE/../"{weave,prover,numeric_plan}.py "$BASE/"
bash check.sh
VALIDATION=1 python3 bench_prover.py >validation.csv
mkdir -p repeat
(cd repeat && VALIDATION=1 python3 ../bench_prover.py >validation.csv)
```
