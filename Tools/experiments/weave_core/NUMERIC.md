# Numeric preservation in Weave Core

The experimental compiler accepts a closed expression over exact string
fields in an exact dictionary with exact string keys. It emits a postfix
program for FLOAT, ADD, SUB, MUL and DIV. An optional outer str selects
the normal text form when using the default destination. No expression
source is executed. Eligible plans use the [native decimal engine](DECIMAL.md). The Python
reference interpreter handles promotion. Both remain separate from
the native integer interpreter. Existing integer plans are unchanged.

After the [Core build](README.md), run in this directory with W set to the
absolute path of the GIL-enabled stock interpreter.

```bash
PYTHONPATH=clean "$W" -X weave-numeric=preserve - <<'PY'
import weave
p = weave.compile_numeric('str(float(s))')
print(weave.explain(p))
assert p({'s': '1.2300'}) == '1.2300'
assert str(float('1.2300')) == '1.23'
PY
```

The compiler reads CPython's existing sys._xoptions when building the plan.
An explicit policy keyword overrides the option. No interpreter patch or
startup registration is involved. Other modules and ordinary Python
expressions retain their original semantics. Unknown policies raise at
plan creation. The policy is fixed for the lifetime of that plan.

| Policy | Contract |
|---|---|
| python (default) | Convert each field with float and apply ordinary Python operators in source order. |
| preserve | Preserve validated decimal text during transport. Round directly at a binary destination. Arithmetic retains Python semantics. |
| exact | Parse finite decimal fields into rationals, evaluate the supported operators exactly, and convert at the requested boundary. |
| diagnose | Return Python results and report input rounding, spelling changes, arithmetic rounding and float32 discrepancies on stderr. |

## Consumer rules

- **str and csv** retain the complete finite decimal spelling in preserve
  mode, including whitespace, signs, scale and exponents. CSV writes one
  cell with its record ending. This preserves text, including integer-like
  text such as 1000. A later type-inferencing CSV reader chooses its own type.
- **json** returns a single numeric JSON token. Preserve keeps a compatible
  float-shaped token such as 1e3 or 1.2300. It emits 1000.0 for 1000 and
  normalizes Python-only syntax such as +01_0. to 10.0. JSON itself has
  one number grammar. This policy preserves float dispatch for Python's
  default JSON reader, which can still round, underflow or overflow.
  A decimal-aware consumer can use json.loads(token, parse_float=Decimal).
  Nonfinite spellings are rejected in JSON under every policy.
- **float32 and float64** return a Python float representing a rounded
  binary value. batch(rows) gives a contiguous memoryview. Direct float32
  uses integer division and nearest-even rounding in target units, including
  subnormals. For 1.000000059604644775390625000001 the Python path yields
  1.0 and direct conversion yields 1 + 2**-23. This is a deliberate change.
- **rational** returns fractions.Fraction under exact policy. Use this
  explicit boundary for SymPy. Fractions have one zero. Other exact sinks
  track signed zero separately. Finite exact decimals use a decimal point.
  A repeating result such as 1/3 renders as a fraction in str and CSV.
  Exact JSON raises ValueError for such a result.
- Invalid syntax raises via float. Special nonfinite tokens use ordinary
  float conversions in preserve mode and are rejected in exact mode.
  Direct transport preserves even a decimal token whose binary64 conversion
  would overflow. The original string can be returned by identity.
- Exact conversion (also used for preserved float32) allows at most 4,096
  characters per token and absolute explicit exponent 4,096. Intermediate
  numerator and denominator are limited to 32,768 bits after each operation.
  Plans are limited to 256 instructions. Python integer printing limits
  still apply. Exceeding these limits can raise. No silent approximation.
  Diagnostics are advisory and may decline comparisons outside the budget.

## Symbolic ensemble and measurements

```python
import sympy as sp
import weave
p = weave.compile_numeric('float(a)/float(b)', policy='exact',
                          destination='rational')
c = sp.Rational(p({'a': '1', 'b': '3'}))
assert sp.Matrix([[3, 1], [1, c]]).det() == 0
```

[Four SymPy 1.14 workloads](ensemble_numeric.py) check a root, an integral,
a determinant and a polynomial factorization. Each compares the rational
result with a known answer and with rationalizing the already rounded
binary64 coefficient. [Timings](numeric-sympy.csv) include creation of the
coefficient and warm symbolic operations. These paths have different answers.
In particular, binary64 cancellation turns the integrand x into zero.
The faster integral therefore does less symbolic work.

[Policy timings](numeric-cost.csv) are warm medians over nine 1,024-row
batches after three warmups, rotating order. They measure process CPU time
per row inside the original reference runner, excluding compilation. They do not
compare with standalone Python. The decimal transport paths avoid binary
conversion. The exact reference arithmetic and direct binary32 rounding
can be considerably more expensive. No energy or application claims follow.

```bash
PYTHONPATH=clean "$W" verify_numeric.py
PYTHONPATH=clean "$W" bench_numeric.py
# Optional, with SymPy and mpmath available to W
PYTHONPATH="clean:$SYMPY_PATH" "$W" ensemble_numeric.py
```

[Checks](verify_numeric.py) include 10,006 libc strtof comparisons on
Linux with the C numeric locale, CLI subprocesses, signed zero, invalid
inputs, nonfinite cases and type-sensitive text. The optional SymPy
ensemble is separate from check.sh.
