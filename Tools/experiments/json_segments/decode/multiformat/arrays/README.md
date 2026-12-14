# Weave native numerical arrays

A numerical destination for the [output IR](../output/README.md).
The same projection can export decimal text or supply a row-major matrix.
Only an accepted row needs its decimal features converted. Identical
features share a conversion within that row. CSV header binding sorts
the requested fields into physical order once, and the output program
stores the results in the requested column order.

## Example

```python
from arrays import Matrix, project

features = project(
    ('signal', 'text', 'reading'),
    ('net', 'int', 'units * price - discount'),
    ('label', 'int', 'target'),
    where='keep',
)
read = Matrix(features, 'csv', 'float32', missing='nan')
doc = ('keep,reading,units,price,discount,target\n'
       '0,unused,1,2,0,0\n'
       '1,1.0e-15,3,7,1,1\n'
       '1,,2,8,0,0\n')
x = read(doc)
assert x.shape == (2, 3) and x.dtype == 'float32'
assert x[0, 1] == 20 and x[1, 1] == 16
```

The native path writes a private bytearray. Calling `read.buffer(doc)`
works without NumPy. The fallback returns an array.array with the same
native element layout. Calling `read.view(buffer)` uses NumPy frombuffer
and reshape. The resulting writable array retains the owner and shares its
memory. This last step copies no data. The builder itself can reallocate
as it grows and trims its buffer. Inputs and results must fit in memory.

## Numeric contract

- Two-byte instructions 6 and 7 convert a source field or a computed
  integer respectively. The order of the instructions determines layout.
  One homogeneous float32 or float64 dtype applies to all columns.
- A text field becomes Python float(value) at the numerical destination.
  Integer expressions use the existing integer reducer before conversion.
  Use text for decimal input, including unquoted JSON numbers. Earlier
  CSV and JSON text destinations retain their existing semantics.
- Missing values raise by default. With missing='nan', empty text and
  null become NaN for source features. Absent keys can still raise.
  The policy does not impute arithmetic operands or predicate inputs.
- Fixed-point tokens with at most 15 digits use an exactly representable
  integer and power of ten followed by one binary64 division. More complex
  decimals use PyOS_string_to_double on a bounded, terminated copy.
  The tests assume ordinary IEEE round-to-nearest execution.
- Float32 follows Python float then narrowing to binary32. This two-step
  conversion can differ from directly rounding the original decimal to
  binary32 near a midpoint. Large integer labels may lose precision.
  Nonfinite values are allowed. Binary32 overflow rounds to signed infinity
  at the overflow midpoint. JSON integer -0 becomes positive zero while
  JSON -0.0 and CSV -0 preserve the negative sign.
- Unsupported syntax, large intermediates and non-ASCII JSON can replay
  through Python. Rejected rows still require valid input syntax. The
  public API is opt-in. It does not intercept arbitrary NumPy programs.

## Measurements

Python 3.12.16 and NumPy 2.3.5 ran the actual CSV-to-ndarray tests. Each
1,000-row CSV has 40 columns. We selected 16 decimal features and one
label. Fixed uses six fractional digits, scientific uses 12 fractional
digits and an exponent. Early and late use fixed-point data and keep
10% of rows with the predicate in the first or last column. All other
cases retain every row.

| Case | Type | vs csv.reader + asarray | vs loadtxt | vs loadtxt with stream ready |
|---|---|---:|---:|---:|
| Fixed | float64 | 12.14× | 3.61× | 2.79× |
| Fixed | float32 | 13.09× | 3.51× | 2.87× |
| Early | float64 | 19.08× | 6.79× | 5.86× |
| Early | float32 | 14.91× | 6.09× | 5.15× |
| Late | float64 | 17.82× | 6.16× | 5.15× |
| Late | float32 | 14.81× | 6.11× | 5.28× |
| Scientific | float64 | 6.37× | 1.81× | 1.57× |
| Scientific | float32 | 6.55× | 1.77× | 1.65× |

The ordinary reader uses positional indices and float conversion. NumPy
uses loadtxt with usecols and, when needed, a boolean selection on the
loaded matrix. The last column excludes StringIO creation for loadtxt.
All methods bind headers on each call. The Weave projection is precompiled.
Every result matched in shape, dtype and bytes. Filtered speedups include
avoiding conversions and the intermediate unfiltered array.

**Memory depends on selectivity.** With a prepared stream the early
float64 case peaked at 15,181 traced bytes for Weave and 174,762 for
loadtxt, including a 13,600-byte final matrix. For all fixed rows, Weave
peaked slightly higher at 168,181 vs 165,618 bytes for 136,000 bytes
of output. Tracemalloc was run separately with warm inputs and plans.
These measurements exclude process RSS, I/O, energy and model training.

[Timings](times.csv) · [Summary and CPU ranges](summary.csv) ·
[Prepared-stream timings](reuse-times.csv) · [Prepared-stream summary](reuse.csv)

The experimental 3.16 interpreter here had no NumPy installation.
[The separate buffer benchmark](compare_buffers.py) compared Weave to
ordinary Python filling array.array with two floating features, an
integer product and a label, retaining 25% of 1,000 rows. On JSON the
ratios were 3.25× for float32 and 2.93× for float64. On CSV they were
4.89× and 4.58×. [Buffer timings](buffers.csv)

All speedups are reference / Weave process CPU time on one shared
Linux x86-64 host, median of five CPU medians with 12 randomized paired
rounds per CPU. CPU ranges describe variation and are not confidence
intervals. All timed documents ran natively.

## Build and validate

Build the parent output experiment and its prerequisites first. W is the
absolute path of the experimental GIL interpreter. The portable build
extracts the same compiler and CSV traversal using installed Python
headers and only provides the CSV matrix path. Use matching python3 and
python3-config, with NumPy installed for python3. Run here.

```sh
sh check.sh
PYTHONPATH=portable:.:../output python3 -P benchmark.py >times.csv 2>summary.csv
PYTHONPATH=portable:.:../output python3 -P benchmark.py --reuse >reuse-times.csv 2>reuse.csv
. ./env.sh
"$W" -P compare_buffers.py >buffers.csv
```

For CSV alone, once the parent sources exist, use `sh build.sh portable`
and `PYTHONPATH=portable:.:../output python3 -P`. The portable and 3.16
modules are interpreter-specific. Keep their import paths separate.

The [independent oracle](oracle.py) gave 240 CSV matrices on 3.12
and 480 CSV and JSON matrices on 3.16, using the same generated rows.
[Checks](verify_arrays.py) include zero rows, memory sharing, lifetimes,
signed zero, malformed input, missing fields, duplicate replacements and
overflow boundaries. [Rounding tests](rounding.py) covered 100,004 tokens
per dtype. The 3.16 extensions passed optimized and ASan/UBSan checks
with leak detection disabled, including 1,600 existing output comparisons.
The JSON, CSV and array suites ran 1,454 tests with five skips.
