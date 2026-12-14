# Weave Prover v2

An integer can disappear from a calculation while the obligation to read it
survives. Weave Core now distinguishes **validation demand** from **value
demand** and passes the resulting facts to its text writers.

```python
import weave

core = weave.compile('quantity*price - price*quantity')
out = core.bind('dict', 'json')
print(weave.explain(out))
assert out.row_text().literal == '{"total": 0}'
assert out.native([dict(quantity=2**62, price=7)]) == '[{"total": 0}]'
assert out.native([dict(quantity=2)]) is NotImplemented
# out([dict(quantity=2)]) replays the original and raises KeyError('price')
```

The native program contains four 16-bit instructions.

```text
00  CHECK quantity
02  CHECK price
04  ZERO
06  SUM into a fresh accumulator per row
```

## What the compiler knows

- [Abstract interpretation](prover.py) runs over the validated logical
  program once. Each load starts with the signed 64-bit interval. Arithmetic
  propagates exact integer bounds conservatively, even outside that range.
  Commutative operators canonicalize structural keys. Equal operands prove
  a difference zero and a square nonnegative. Zero identities simplify
  enclosing arithmetic. Unknown truth is distinct from false.
- The native compiler folds the CHECK prefix into the existing demand mask
  and starts arithmetic after the prefix. Each producer must still establish
  presence and a valid conversion. The exact-dictionary path guards key
  layout and integer types at runtime. A cached position is checked again
  for each record. Only arithmetic over validated integers is treated as pure.
  The original logical program remains available for Python replay.
- Decimal spelling carries a possible alphabet, inclusive length bounds,
  a Unicode storage width bound in bytes per character, and an optional
  exact literal. For example, a square excludes a minus sign. The text
  writer composes these facts with its already escaped field names and
  punctuation. A constant row becomes one literal instruction at binding.
  The output specification owns the string. Proofs retain no input records.
- The same immutable `core.proof` serves all 16 bindings. For a text binding,
  `out.row_text().excludes(chars)` proves absence in a successfully generated
  native row. False means unknown. CSV includes its row ending. Headers,
  JSON brackets and inter-row separators are outside this query. Facts
  describe individual rows, never the running sum or arbitrary replay.

This opt-in implementation covers Core's single unconditional integer
expression. It makes no assumptions about overloaded arithmetic, does not
infer dictionary shape from samples and does not rewrite general Python.
The separate v1 string analyzer and conditional multi-output compiler
remain independent. Ownership and layout checks are specific to these
producers and sinks. This is not a general lifetime analysis. Resource
exhaustion and allocation timing can differ when operations disappear.

## Evidence

[Tests](verify_prover.py) compare 107 expressions, including 100 seeded
expression trees, across all 16 bindings on signed boundary values.
They check native results, text bounds, array bytes, invalid instruction
sequences, missing fields, duplicate JSON keys, observable conversion order
and fallback. [Audit counters](verify_progress.py) for three cancellation
rows changed from three promoted expressions to zero, with zero completed
native binary operations. This measures elimination separately from timing.

All 1,712 prover, 3,328 core and 3,968 continuation comparisons passed,
including runs with ASan and UBSan on the extensions (leak checks off).
Also passed 1,600 text and 480 matrix comparisons. Standard-library JSON,
CSV and XML suites ran 959 tests with 18 skips.

## Performance against continuations (fc0f4cd)

Each cell is the geometric mean of 16 median paired CPU time ratios.
Larger than one favors the prover. The inputs are synthetic 1,024-row
batches. No claim about prevalence in applications follows from these cases.

| Expression | First sweep | Repeat |
|---|---:|---:|
| q × p, unchanged control | 1.006× | 0.998× |
| q × p − p × q | 1.200× | 1.205× |
| Same cancellation, both inputs 10¹² | 2.833× | 2.816× |
| q + (p − p) | 1.060× | 1.065× |

Wide cancellation on dictionaries to sum reached 7.91× and 7.60×.
For small cancellation on dictionaries to JSON, the ratios were 1.52×
and 1.53×. The unchanged CSV to JSON control moved from 0.963× to
1.008×. XML to sum for partial cancellation remained slightly slower
(0.977× and 0.986×). Individual timings vary on the shared host.

[First sweep](prover.csv) · [Pairs](prover-pairs.csv) ·
[Repeat](repeat/prover.csv) · [Repeat pairs](repeat/prover-pairs.csv)

The [harness](bench_prover.py) uses isolated workers on the same Linux
x86-64 GIL CPython 3.16 executable. Eight paired rounds on each of four
CPUs alternate order with randomized starting worker. Ratios are medians
of CPU medians. Min and max show variation across CPUs, not confidence
intervals. Both workers require native results and check output outside
timing. Imports, construction, compilation, binding and I/O are excluded.

[Warm compilation](compile-cost.csv) has a real cost. Medians across four
CPU medians went from 22.6 to 28.2 microseconds for the product, 29.7 to
42.8 for cancellation and 27.5 to 36.7 for partial cancellation. Reuse the
compiled plan. Changed programs currently build a second capsule after
validating the original. No energy or memory savings were measured here.

Build the [previous revision](https://github.com/Ruach-Tov/cpython/tree/fc0f4cded34153e8b72751044fe6b63b22dcb928/Tools/experiments/weave_core)
and this one as in [README](README.md) with the same exported W. BASE
must contain the previous weave.py alongside its generated modules.

```bash
export BASE=/absolute/path/to/previous/Tools/experiments/weave_core/clean
cp "$BASE/../weave.py" "$BASE/"
bash build.sh
bash check.sh
python3 bench_prover.py >prover.csv
python3 bench_compile.py >compile-cost.csv
mkdir -p repeat
(cd repeat && python3 ../bench_prover.py >prover.csv)
```
