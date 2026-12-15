# Guarded cancellation in Weave exact plans

A reduced denominator may be too large for a native slot and still have
no bearing on the answer. The [experimental compiler](algebra.py) recognizes
six identities in the postfix program before native execution.

| Expression | Compiled action | Required checks |
|---|---|---|
| (x / y) * y, (x * y) / y | KEEP_NONZERO | Validate y, require nonzero |
| (x + y) - y, (x - y) + y | KEEP_SUM | Validate y, canonicalize a zero result to +0 |
| y / y | SELF_ONE | Validate y, require nonzero |
| y - y | SELF_ZERO | Validate y, return +0 |

Here x can be a computed subtree. Each y must be the same direct field.
The matcher selects disjoint occurrences in one forward pass. It keeps
the first load, replaces one two-byte word and leaves the skipped words
in place. This saves execution work while keeping every original offset
valid for [continuation](HANDOFF.md). An example follows.

```python
import algebra

p = algebra.compile_numeric('float(x)/float(y)*float(y)',
                            policy='exact', destination='json')
print(algebra.explain(p))
assert p(dict(x='7',y='65537')) == '7.0'
assert p(dict(x='-0',y='-3')) == '-0.0'
```

## Safety argument

The [native loop](algebra.patch) operates on exact dictionaries with exact
string keys and values under the GIL. The matched instructions cannot call
Python between reads. A failed load resumes the original expression or
raises its error before applying the rewrite. Zero divisors return to the
original evaluator at the first replaced word with the live operands.
Non-native inputs can still incur the full cost of ordinary evaluation.

Native values have a 64-bit coefficient, at most 512 places of decimal
scaling and a 16-bit denominator. The individual numerator and denominator
are each below 1,800 bits. Even an unreduced binary product or cross-sum
of two such inputs fits below 3,602 bits, safely inside the 32,768-bit
rational budget. The second skipped result is the original operand or a
small constant. Inputs outside these bounds use the original evaluator.
This proof only applies to the explicit exact policy. Ordinary binary
floating-point cancellation can lose precision.

## Results

[Paired measurements](algebra-pairs.csv) · [Summary](algebra-results.csv) ·
[Repeat pairs](repeat/algebra-pairs.csv) · [Repeat summary](repeat/algebra-results.csv)

[Harness](bench_algebra.py) compares with weave-progressive-arithmetic-v1
on a GIL-enabled CPython 3.16 build. Synthetic fixtures use 512 string rows,
six sweeps per measurement, eight alternating pairs per pinned CPU and four
CPUs. We check both engines against the exact evaluator before timing.
Ratios are medians of per-CPU median paired process CPU time ratios.
CSV extrema describe CPU medians, not confidence intervals. Setup,
compilation and validation of benchmark outputs are excluded.

| Fixture | First | Repeat |
|---|---:|---:|
| Thirds cancelled to JSON | 1.15× | 1.32× |
| Thirds cancelled to binary32 | 1.31× | 1.40× |
| Eighths cancelled to text | 1.17× | 1.23× |
| Division by 65537 cancelled to text | 48.14× | 43.93× |
| Two cancellations | 1.46× | 1.47× |
| Self division | 1.16× | 1.14× |
| Whitespace input fallback | 1.00× | 1.00× |
| Unchanged invoice control | 0.95× | 0.97× |

The invoice control uses the identical progressive executor on both sides.
Its variation cautions against interpreting small differences. The largest
speedups require a specific workload that would otherwise promote.

A [separate experiment](bench_cliff.py) uses the **same compiled extension**
with and without rewriting and renders JSON for x from 1 through 512.
[Results](algebra-cliff.csv) show that 65537, 65539 and 131074 cause
512 promotions each before and zero after. For 65538, absorbing a factor
of two leaves 32769, which fits, and both versions stay native. The
rewrite improves that case by 1.47× and the 65537 case by 49.02×.
These measurements do not establish application-wide speedups.

## Reproduction

Use the Core build environment with W pointing to the absolute interpreter
path. Run from this directory with a compiler supporting 128-bit integers.

```bash
bash build.sh
export PYTHONPATH="$PWD/clean:$PYTHONPATH"
DEST=progressive PROGRESSIVE=1 bash build_ratio.sh
DEST=algebra_native PROGRESSIVE=1 ALGEBRA=1 bash build_ratio.sh
"$W" verify_algebra.py
"$W" bench_algebra.py >algebra-results.csv
"$W" bench_cliff.py >algebra-cliff.csv
```

[Verification](verify_algebra.py) includes 50,400 deterministic comparisons
of results or exceptions over six destinations. Additional checks cover
missing fields, zero divisors, subclasses, spelling and rational budgets,
and promotion after an optimized prefix. These checks passed both normally
and with ASan and UBSan on the algebra extension, leak detection disabled.
