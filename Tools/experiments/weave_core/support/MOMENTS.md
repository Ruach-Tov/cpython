# From ordered pairs to power sums

Run `../../../../python -X weave=explain distance.py` from this directory.
The example asks for the sum of squared differences over all ordered pairs,
including the diagonal. The two loops visit the same collection independently.

For each monomial, sum the two factors independently. Write Mₖ for the sum of
the kth powers of the inputs, with M₀ equal to the number of inputs.

    Σᵢ Σⱼ xᵢᵃ xⱼᵇ = Mₐ Mᵦ
    Σᵢ Σⱼ (xᵢ − xⱼ)² = M₂ M₀ − 2 M₁ M₁ + M₀ M₂
                      = 2 M₀ M₂ − 2 M₁²

This is a general polynomial expansion. Swapping the two indices yields the
same product, so the compiler collects both coefficients before choosing which
powers to compute. For a cubed difference they all cancel. Even then, Weave
checks every element because Python objects can customize subtraction.

## Experimental boundary

In a main source script, use a top-level single-argument function with either
a sum of a two-loop generator or a zero accumulator, nested loops with += and
a final return. Both loops must traverse the parameter without filtering.
The compiler accepts bounded integer polynomials through degree six. It limits
expression size and coefficient growth. The runtime requires stable exact
lists or tuples of exact ints and checks the sum binding for generators.
Unsupported cases run the original Python body. This assumes trusted scripts,
ordinary builtins and no concurrent or reentrant modification of the input.
Floating-point reassociation would change rounding and is excluded.

Quiet mode (`-X weave=on`) defers analysis until the estimated work for that
function reaches 65,536 ordered pairs. A single call with 256 items suffices.
Calls below 32 items bypass the reduction. Explain mode shows the derivation
immediately and reports runtime decisions. Each required positive power takes
one pass after validation. With fixed degree this takes linear arithmetic work
and a bounded number of accumulators. Integer bit costs still vary.

## Measurements

The fixture commit 63207b5e11c5 preceded implementation. The four reserved
examples are synthetic and were known when designing the experiment. They
test generalization within the grammar, not adoption in external programs.
All 44 results across 11 functions and four sizes agreed with the recorded
answers in plain, quiet and explain runs. Explain reported 28 reductions.
Four controls cover absolute differences, filtering, side effects and floats.

Warm timings compare the same development interpreter without the switch
and with quiet Weave. Guards are included. Each ratio divides the two medians
from three process pairs with three batches each. The range gives the smallest
and largest individual batch ratios, not a confidence interval. Batches within
one process are correlated. All 28 median ratios exceeded 8.7×.

| Function at n = 1024 | Plain ms | Quiet µs | Ratio | Batch range |
| --- | ---: | ---: | ---: | ---: |
| dispersion | 49.797 | 80.16 | 621× | 374–758× |
| exposure | 31.168 | 37.98 | 821× | 514–929× |
| offset | 87.598 | 80.07 | 1094× | 961–1349× |
| fourth_gap (reserved) | 59.423 | 189.29 | 314× | 167–337× |
| feature_kernel (reserved) | 88.107 | 127.98 | 688× | 549–727× |
| calibration (reserved) | 79.617 | 79.97 | 996× | 838–1068× |
| antisymmetric (reserved) | 57.904 | 17.81 | 3252× | 1464–3963× |

Fresh processes run dispersion once with no output. These medians include
launch, script compilation, execution and exit. Each row uses 15 randomized
pairs after one warmup pair. The small cases show no clear benefit.

| Items | Plain ms | Quiet ms | Quiet wins |
| ---: | ---: | ---: | ---: |
| 32 | 13.42 | 12.63 | 8 |
| 128 | 12.72 | 13.40 | 7 |
| 256 | 14.95 | 13.90 | 10 |
| 512 | 24.72 | 15.00 | 15 |
| 1024 | 63.11 | 15.44 | 15 |

To reproduce in a built checkout, run the following here. The benchmark
replaces moments.csv and moments_startup.csv. Keep assertions enabled.

```sh
sha256sum -c moments.freeze
../../../../python check_moments.py
../../../../python check_explain.py
../../../../python bench_moments.py
```
