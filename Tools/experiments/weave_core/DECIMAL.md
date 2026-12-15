# Native exact decimals

Weave's [numeric compiler](NUMERIC.md) now lowers exact plans and single-field
preserved float32 conversions to a small C interpreter on GCC/Clang builds
with 128-bit integers. The Python implementation remains available on other
builds. Ordinary Python code, the default numeric policy and the spelling
transport path are unchanged.

```python
import weave

p = weave.compile_numeric('float(a)*float(b)+float(x)/float(y)', policy='exact')
r = dict(a='12.34', b='100', x='1', y='2')
assert p(r) == '1234.5'
assert p.probe(r) == ('native', 7, 1)
r['y'] = '3'
assert p.probe(r) == ('promote', 5, 3)
assert p(r) == '3703/3'
assert p(r) == p.reference(r)
```

The second call reaches division with 1234, 1 and 3 on the stack. It
continues at instruction 5 with those three values. The multiplication
is finished. A new call starts with an empty native stack.

## Representation and boundaries

Each two-byte instruction carries an opcode and a field index or zero.
Each 16-byte stack slot contains a signed 64-bit coefficient, 32-bit
decimal exponent and sign information for zero. The value is the
coefficient times ten to the exponent. Normalizing trailing zeros lets
even an INT64_MAX coefficient multiply by ten without promotion.

The [native engine](native_decimal.c) accepts plain ASCII decimals up to
37 characters. It normalizes into exponents from −512 to 512. Scratch
arithmetic uses bounded 128-bit integers. Addition aligns at most 19
places. Division reduces by the greatest common divisor, then factors the
remaining denominator into twos and fives. Other prime factors require
rational arithmetic. Unsupported spellings, overflow, division by zero
and exceeded fast-path bounds transfer to the [reference interpreter](numeric_plan.py)
with the live stack and instruction position. Its original errors and
resource limits apply. The row must be an exact dictionary with exact
string keys and exact string inputs. No state is retained between rows.

Text and single-number JSON are formatted directly. A numeric CSV cell
adds CRLF. Binary64 uses CPython's decimal converter. For exponents from
−18 through 18, binary32 uses exact quotient and remainder with ties to
even. Other exponents go to the reference rounder. A rational destination
constructs a Fraction even if the whole calculation fit. The diagnostic
probe returns status, instruction index and live depth. A boundary status
means all arithmetic completed natively. A promote status describes the
first instruction requiring the reference interpreter. The probe alone
does not validate the remaining expression.

## Coverage and correctness

[Tests](verify_decimal.py) checked 50,400 results or exceptions against
the Python evaluator over all six destinations. A separate set of 10,008
float32 cases required native completion and matched libc strtof bit for
bit. Both checks passed with ASan and UBSan on the extension, leak detection
off. The four SymPy examples also passed.

For independent arithmetic inputs we used the simple binary operand lines
from CPython's bundled add, subtract, multiply and divide decTest files.
We computed expectations using Fraction directly from the input strings.
The corpus includes context-specific rounding and exceptional cases. This
is an exact arithmetic coverage study, not a decimal standards conformance test.

| Operation | Native arithmetic | Promoted at input | Promoted at operator | Excluded |
|---|---:|---:|---:|---:|
| Add | 1,462 | 96 | 297 | 219 |
| Subtract | 544 | 33 | 0 | 104 |
| Multiply | 197 | 74 | 27 | 223 |
| Divide | 332 | 39 | 42 | 218 |

All 3,143 included calculations agreed. 2,535 (80.7%) finished arithmetic
natively before the requested Fraction boundary. Exclusions include
nonfinite or unsupported inputs, excessive exponents and division by zero.
These inputs are deliberately challenging and do not estimate production
workload frequency.

## Timings

[First sweep](decimal-results.csv) · [Pairs](decimal-pairs.csv) ·
[Repeat](repeat/decimal-results.csv) · [Repeat pairs](repeat/decimal-pairs.csv)

Ratios compare current execution with the Weave Python exact interpreter at
[bd6212c](https://github.com/Ruach-Tov/cpython/commit/bd6212c4060164432192cce23f4572f7204f587b).
Both use the same CPython 3.16 GIL executable with its C decimal accelerator
built locally against libmpdec 2.5.1. Direct Decimal uses ordinary Python
expressions with C-backed Decimal and the default context. That comparator
is included only when the fixture has matching numerical answers. Decimal
can retain a different number of trailing zeros. Its times include text
or float conversion, as appropriate.

| 512-row fixture | Promoted | Speedup vs previous, two runs | Native plan ns/row | Direct Decimal ns/row |
|---|---:|---:|---:|---:|
| Sum to text | 0 | 38.56× / 39.36× | 222 / 222 | 431 / 444 |
| Invoice to JSON number | 0 | 50.76× / 49.13× | 255 / 255 | 634 / 626 |
| Terminating division | 0 | 34.10× / 32.68× | 248 / 249 | 518 / 516 |
| Mixed division | 264 | 3.26× / 3.36× | 2,642 / 2,469 | — |
| Thirds to Fraction | 512 | 1.87× / 1.88× | 3,800 / 3,713 | — |
| Invoice to binary32 | 0 | 51.05× / 50.93× | 251 / 261 | — |
| Invoice to binary64 | 0 | 29.41× / 29.89× | 383 / 394 | 843 / 825 |
| Cancellation | 0 | 48.08× / 51.27× | 277 / 277 | 697 / 765 |
| Wide products | 512 | 1.72× / 1.73× | 5,289 / 4,970 | 512 / 494 |
| Wide inputs | 512 | 1.006× / 0.984× | 10,075 / 9,305 | 561 / 564 |

The invoice multiplies a price by a quantity and adds a fee. A hand-coded
integer-cents control specialized for its fixed-scale strings produced the
same spelling in 904 and 860 ns per row. These are end-to-end row costs
including dictionary access, parsing and output. They do not measure
isolated CPU arithmetic throughput. Promotion on the first operand is
near parity with the previous evaluator. Wide inputs and products are
substantially slower than direct Decimal on these fixtures.

[Harness](bench_decimal.py) uses in-process, warmed, alternating paired
measurements with eight rounds per CPU across four pinned CPUs. Ratios
are medians of CPU median old/new time ratios. Min and max are extremes
of those CPU medians. Absolute times are separate medians. We check
outputs and count native prefixes outside timing. Compilation, imports
and input construction are excluded. We did not measure energy.

Follow the [Core build](README.md). Use a stock interpreter with _decimal
available for the benchmark and export OLD_NUMERIC as the absolute path
of the previous numeric_plan.py. Keep any extra _decimal directory in
PYTHONPATH. The script requires the C accelerator to avoid overstating gains.

```bash
bash build.sh
bash check.sh
export PYTHONPATH="$PWD/clean:$PYTHONPATH"
"$W" bench_decimal.py >decimal-results.csv
mkdir -p repeat
(cd repeat && "$W" ../bench_decimal.py >decimal-results.csv)
```
