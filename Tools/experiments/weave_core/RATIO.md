# Can we keep thirds in a native word?

One third is 0.1 in base three. A stored radix can make a repeating
decimal finite. A second option is to keep the decimal scale independent
of the remaining denominator. This experiment models the first option
and implements the second in C alongside [native decimals](DECIMAL.md).

## How often?

The same 413 eligible IBM divide cases that exercised the previous
engine gave 332 native calculations, 39 input promotions and 42 operator
promotions. Of those 42, **23** could fit a signed 64-bit coefficient
times a 16-bit radix raised to a signed power between −512 and 512.
Our scaled ratio implementation completed exactly the same 23.
This takes native arithmetic coverage from 80.4% to 86.0% of the
division cases, or from 2,535 to 2,558 of 3,143 across all four operations.
The requested Fraction still gets created at the output boundary.
This corpus does not predict the frequency in applications.

For a reduced nonintegral n/d, a radix b and negative exponent −k work
if d divides b**k and n*(b**k/d) fits the coefficient. For each k, the
smallest candidate b uses each prime factor of d with multiplicity
ceil(multiplicity/k). Larger b can only increase the coefficient magnitude.
Once k reaches the largest multiplicity the minimum base stops decreasing.
[The model](verify_ratio.py) allows a fresh radix at each operation and
ignores the cost of finding or converting bases. It measures feasibility
only. The 42 operator misses were all nonintegral.

| Exact value | Variable radix fits | Native scaled ratio fits |
|---|---|---|
| 1/3 | yes | yes |
| 1/3**15 | yes | no |
| 1/3 + 1e-18 | no | yes |

## Implementation

[The extension variant](scaled_ratio.patch) narrows the exponent to 16 bits
without changing its accepted range. A 16-bit unsigned denominator occupies
the space saved. Each slot remains 16 bytes. Each instruction remains two
bytes. [Arithmetic](scaled_ratio.h) computes c * 10**e / d, cancelling common
factors and absorbing factors of two and five into the decimal scale.
If d returns to one, normal decimal output resumes. Overflow and unsupported
operations transfer all live values to the exact evaluator. Binary32 rounds
the scaled ratio once in the supported range. Text and CSV can emit a
reduced fraction. Nonterminating JSON output still raises ValueError.

[Experimental routing](ratio_plan.py) selects the original evaluator for
plans without division. Exact native plans with division are recompiled
for the variant during setup. There is no per-row router. The default
compiler remains unchanged. Terminating divisions are still a regression.
A future option is to start in decimal and switch only at the first
nonterminating division, retaining the live stack.

## Measurements

[First run](ratio-results.csv) · [Pairs](ratio-pairs.csv) ·
[Repeat](repeat/ratio-results.csv) · [Repeat pairs](repeat/ratio-pairs.csv)

[Benchmark](bench_ratio.py) compares both engines directly, bypassing
routing so that the cost of using the variant indiscriminately is visible.
The baseline is native decimal v1 at 24daf77. Each fixture uses 512 synthetic
rows, six loops per measurement and eight alternating pairs per pinned CPU
on four CPUs in one warmed CPython 3.16 process. Results are median CPU
median time ratios. Files also show extremes of CPU medians. Absolute times
varied under shared load, including concurrent verification during the first
run. Inputs, compilation and checks are outside timing. All outputs matched
the Python exact reference. No energy measurements were made.

| Fixture | Speedup, first / repeat |
|---|---:|
| Thirds followed by cancellation to JSON | 30.63× / 30.92× |
| Thirds to binary32 | 20.40× / 22.62× |
| Sum of two ratios | 18.98× / 21.62× |
| Thirds plus one cent | 14.79× / 16.32× |
| Thirds to text | 9.41× / 9.26× |
| Mixed division to text | 5.80× / 6.24× |
| Thirds to Fraction | 2.24× / 2.24× |
| Spill to arbitrary precision | 1.87× / 1.86× |
| Terminating division | 0.82× / 0.85× |
| Invoice to JSON, forced variant | 0.83× / 0.85× |

The mixed division fixture went from 264 operator promotions to zero.
The cancellation case uses (3i+1)/3 times 3, where the intermediate
must remain exact. Both engines execute the operations. Neither compiler
eliminates the divide and multiply algebraically.

## Reproduction

Follow the Core build with W set to the absolute interpreter path.
Use a GCC or Clang build with 128-bit arithmetic and C-backed decimal.

```bash
bash build.sh
export DEST="$PWD/radix" PYTHONPATH="$PWD/clean:$PYTHONPATH"
bash build_ratio.sh
PYTHONPATH="$PWD:$PYTHONPATH" "$W" radix/verify_decimal.py
"$W" verify_ratio.py
"$W" bench_ratio.py >ratio-results.csv
mkdir -p repeat
(cd repeat && "$W" ../bench_ratio.py >ratio-results.csv)
```

The variant passed 50,400 existing differential checks, 10,008 direct
binary32 checks against strtof and 36,000 additional two-ratio differential
checks across six sinks. We repeated them with ASan and UBSan on the variant
extension, leak detection disabled.
