# Direct rounding and affine feature fusion

An opt-in extension of [Weave native arrays v1](../arrays/README.md).
Every matrix uses direct rounding to its destination type by default.
An optional map of output names to (scale, bias) pairs requests native
fused multiply-add during realization. Source features can be reused with
different coefficients. Columns omitted from the map pass through unchanged.

```python
from arrays import Matrix, project

p = project(('raw', 'text', 'x'), ('adjusted', 'text', 'x'),
            ('label', 'int', 'target'), where='keep')
read = Matrix(p, 'csv', 'float32', affine={'adjusted': ('0.5', '-1.25')})
x = read('keep,x,target\n0,ignored,1\n1,3.5,0\n')
assert x.tolist() == [[3.5, 0.5, 0.0]]
```

## Rounding contract

1. Convert the input token and each constant independently to the selected
   dtype, with ties to even. Decimal strings preserve the intended decimal
   value. A Python float supplied as a coefficient already has a binary64
   value. Integer expressions complete in integer arithmetic first.
2. For a transformed column compute the exact product and sum of **those
   typed operands**, then round once to the same dtype with fmaf or fma.
   The program never silently contracts ordinary Python expressions.
   This does not promise one rounding of an entire real-valued decimal
   expression. That would have different semantics.
3. Store the typed result in the row-major buffer. The handoff to NumPy
   continues to share the finished buffer.

Two examples distinguish these contracts.

- The decimal `1.000000059604644775390625000001` rounds directly to binary32
  `0x3f800001`. Via binary64 it becomes a midpoint and then `0x3f800000`.
- For binary32 operands x = 1 − 2⁻²³, scale = 1 + 2⁻²³ and bias = −1,
  two rounded operations give zero. FMA gives the exact residual −2⁻⁴⁶.
  The analogous binary64 case gives −2⁻¹⁰⁴.

[Native code](matrix.h) uses division on exactly representable operands,
an integer quotient and remainder for bounded fixed-point binary32 cases,
and C-locale strtof_l for the remaining short binary32 tokens. Binary64
uses exact operands or CPython's decimal converter. The binary32 cache
can widen an already rounded value exactly. Signed zero, infinities,
overflow and subnormals are supported. Coefficients must be finite in the
destination type. NaN payloads are unspecified.

[Python replay](precision.py) preserves JSON floating tokens until use
and uses rational arithmetic for finite conversions and FMA. This is
deliberately more expensive. Unsupported syntax, non-ASCII JSON, long
tokens and oversized integer intermediates may cause replay. The prior
matrix API limits still apply. The new native path assumes IEEE binary32
and binary64, round-to-nearest, gradual underflow and a platform with
POSIX locale support and strtof_l. Tested on Linux x86-64 with glibc.

## Verification

The previous test oracle narrowed Python floats. In its generated corpus,
46 of 38,400 binary32 elements needed a different answer. The revised
[oracle](oracle.py) compares the exact decimal with neighboring binary32
values. This corpus deliberately includes midpoint cases, so the count
does not estimate frequency in real datasets.

[Tests](verify_fusion.py) generate 1,848 signed boundary tokens per dtype,
including subnormals and ties. Of those, 1,635 binary32 and 327 binary64
tokens per source also exercise the short native path. The old narrowing
rule disagrees on 616 of the deliberately challenging binary32 tokens.
The tests also cover 2,001 transformed and untransformed pairs per dtype
and source, 16,566 fixed-point conversions, integer rounding, negative
zero, malformed plans, overflow and fallback. CSV and JSON use the same
numeric sink. The 3.12 CSV build includes NumPy. The experimental 3.16
build exercises the buffer API with both producers.

A further 12,306 exponent cases check the scientific conversion path.
For up to 15 mantissa digits and effective decimal denominators up to
10¹⁸ the binary32 path can use an exact ratio. Wider intermediates use
the compiler's unsigned 128-bit extension. The remaining general cases
use libc. The narrower version of this experiment used strtof_l for
all scientific notation, which made that float32 workload substantially
slower than v1. The bounded exponent path corrected that regression.

## Cost of affine transformation

The benchmark uses 1,000 CSV rows, 40 fields, 16 selected features and
one label. Fixed decimal and scientific notation retain all rows. Early
and late refer to the position of a filter retaining 10%. Only the 16
features have nontrivial transforms. Powers of two give exact products
in this dataset so that separate NumPy operations and FMA are comparable.
Every timed transformation was checked for identical output bytes.
The cancellation tests above deliberately cover cases where they differ.

| Case | dtype | vs direct parser + NumPy in place | vs direct parser + NumPy temporaries | vs v1 + NumPy in place |
|---|---|---:|---:|---:|
| Fixed | float32 | 1.081× | 1.073× | 0.873× |
| Fixed | float64 | 1.096× | 1.084× | 0.998× |
| Early | float32 | 1.039× | 1.016× | 1.188× |
| Early | float64 | 1.053× | 1.109× | 1.114× |
| Late | float32 | 0.912× | 1.092× | 1.038× |
| Late | float64 | 1.030× | 1.061× | 1.376× |
| Scientific | float32 | 0.971× | 1.000× | 1.380× |
| Scientific | float64 | 1.022× | 1.133× | 0.981× |

Ratios are reference CPU time divided by fused CPU time. Below one is
slower. The first two columns isolate fusion with the same direct parser.
The third includes the change in conversion, compilation flags and
separate processes. Fixed float32 is a remaining regression against v1.
The scientific float32 result against v1 ranged from 1.055× to 1.749×
across CPU medians. Many smaller differences span parity. These are
observations on one shared Linux machine, not confidence intervals.

For fixed float32 the traced peak was 84,371 bytes with fusion, 118,039
for in-place NumPy and 186,135 with temporaries. On all eight workloads
fusion had the same traced peak as parsing without any transform.
Measurements exclude prebuilt input, compilation, I/O and energy.
Tracemalloc does not measure process RSS.

[Paired timings](times.csv) · [Summary and CPU ranges](summary.csv) ·
[v1 paired timings](v1-times.csv) · [v1 medians and CPU ranges](v1.txt)

## Reproduce

Build the parent native-arrays experiment, including its portable module.
Use matching python3 and python3-config, with NumPy installed. Export W
as the absolute path of the experimental GIL CPython 3.16 interpreter.
The tests use the default build and the compiler's libm implementation
of FMA. The timed build below requires x86 FMA support. Disassembly of
the timed extension showed scalar vfmadd132ss and vfmadd132sd instructions.
Automatic contraction is disabled. No fast-math flags are required.

```sh
sh check.sh
DEST=hw EXTRA_FLAGS=-mfma sh build.sh portable
PYTHONPATH=hw:.:../output python3 -P verify_fusion.py portable
python3 -P compare_v1.py >v1-times.csv 2>v1.txt
PYTHONPATH=hw:.:../output python3 -P benchmark.py >times.csv 2>summary.csv
```

The timed build used Python 3.12 and NumPy 2.3.5. Each result is the
median of five CPU medians on CPUs 1–5. The same-parser comparison uses
20 randomized rounds per CPU, the separate v1 comparison 16. The latter
checks SHA-256 digests of both raw and transformed results before timing.
