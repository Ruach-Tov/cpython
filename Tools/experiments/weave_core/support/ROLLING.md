# Combining power sums with moving windows

Run `../../../../python -X weave=explain rolling_demo.py` here. The demo
alternates 10¹² and 10¹² + 1. The variance is 0.25 in every even window.
One Python expression returns 0.25 and another returns 0.0 because it
rounds two large quantities before subtracting them. Weave preserves
both answers. This is an optimization under ordinary Python semantics,
including the numerical limitations of the original formula.

## Derivation

Let M(a,b) sum xᵃ yᵇ over the current aligned window of width w.
The compiler identifies the monomials needed inside each sum and assigns
one accumulator to each distinct exponent pair. M(0,0) is simply w.

    variance   = (w M(2,0) − M(1,0)²) / w²
    covariance = (w M(1,1) − M(1,0) M(0,1)) / w²

For sample statistics the denominator can instead be w(w−1). The source
expression supplies the denominator. The compiler knows neither statistic
by name. For example, the same rule derives three running sums for
Σ(x−y)² from M(2,0) − 2 M(1,1) + M(0,2).

For each requested pair, add the incoming monomial and subtract the outgoing
one. Update all accumulators before evaluating the original output expression.
No intermediate slice or per-window zip is needed. With k distinct nonconstant
moments, n samples and bounded degree, arithmetic work is O(kn), with O(k)
auxiliary integers plus the result list. Integer bit costs can grow.

## Implementation and boundaries

The [window recognizer](../../../../Lib/_weave/windows.py) checks range and
slice endpoints. The [rolling compiler](../../../../Lib/_weave/rolling.py)
uses the existing polynomial expander inside sums. Its generated Python
loop uses fixed syntax, internal slots and bounded integers. No source
identifiers or arbitrary expressions are copied into generated code.
Compilation and execution may be visible to audit hooks. An arithmetic
exception returns control to the source body for normal error reporting.

This is an opt-in main-script experiment for trusted programs with ordinary
builtins and stable exact lists or tuples of exact ints. The function takes
one or two signals followed by a width. A second signal must have equal
length. Recognized generator terms have total degree at most six. Aligned
zip arguments may be reversed. The frontend accepts complete unit-stride
slices in list comprehensions and simple append loops. Offset slices, floats,
custom containers and changed builtin bindings fall back. This does not
accelerate arbitrary statistics library calls or floating-point signal data.

As in the original window plan, the width must be at least 16 with at least
32 additional samples. For quiet execution, qualifying generator expressions
now trigger analysis after an estimated 65,536 sample visits. Plain slice
sums retain the 524,288 threshold. At n = 2,048 and w = 256 the estimate is
459,008. The original threshold missed a single expensive call. The pilot
CSVs record that policy. We adjusted the threshold after observing those
results, so the final sweep is a retest on the same synthetic examples.

## Reproduction

Commit e9cf2ce froze the earlier low-pass cases. Commit d1915cf froze this
experiment's nine functions at five widths before implementation. All 45
output fingerprints matched for plain, quiet and explain runs. Explain
reported 24 reductions. A separate test compares 10 randomized polynomial
expressions across window sizes and large signed inputs.

Run from this directory in a built checkout, with assertions enabled.
The benchmark overwrites rolling.csv and rolling_startup.csv.

```sh
sha256sum -c rolling.freeze
../../../../python -m unittest check_rolling check_windows check_triangles check_moments check_explain
../../../../python bench_rolling.py
```

## Timing

The baseline is the same development interpreter without a Weave flag.
Warm calls include guards, output allocation and disposal. Each row uses
seven randomized process pairs after specialization. Ratios divide the
medians. Ranges are observed paired wall-time ratios, not confidence
intervals. The shared host showed considerable variation. Fresh runs use
nine pairs after a warmup pair and include launch, script loading, data
generation, one call, endpoint checks and exit without printing.

### Warm calls over 2,048 samples

| Function | Width | Plain ms | Quiet ms | Wall ratio | CPU ratio | Wall range |
|---|---:|---:|---:|---:|---:|---:|
| variance | 4 | 1.21 | 1.275 | 0.949× | 0.949× | 0.894–1.634× |
| variance | 16 | 2.704 | 0.591 | 4.576× | 4.578× | 4.181–7.658× |
| variance | 64 | 9.353 | 0.634 | 14.748× | 11.814× | 10.592–17.936× |
| variance | 256 | 22.283 | 0.618 | 36.054× | 35.997× | 25.821–61.04× |
| variance | 1024 | 45.772 | 0.444 | 103.119× | 103.036× | 70.255–175.655× |
| covariance | 4 | 2.206 | 2.578 | 0.856× | 0.855× | 0.605–1.465× |
| covariance | 16 | 4.523 | 0.738 | 6.125× | 6.149× | 3.827–9.009× |
| covariance | 64 | 10.716 | 0.743 | 14.421× | 14.371× | 9.388–18.154× |
| covariance | 256 | 30.967 | 0.911 | 33.979× | 33.946× | 31.338–52.048× |
| covariance | 1024 | 71.892 | 0.64 | 112.36× | 107.053× | 81.214–213.867× |
| raw_variance | 4 | 1.386 | 1.529 | 0.906× | 0.908× | 0.523–2.053× |
| raw_variance | 16 | 2.926 | 0.602 | 4.856× | 4.863× | 2.453–8.438× |
| raw_variance | 64 | 7.789 | 0.683 | 11.399× | 11.369× | 8.849–22.207× |
| raw_variance | 256 | 25.921 | 0.649 | 39.941× | 37.696× | 28.011–78.319× |
| raw_variance | 1024 | 53.082 | 0.566 | 93.816× | 93.71× | 27.539–264.332× |
| sample | 4 | 1.261 | 1.737 | 0.726× | 0.777× | 0.553–0.957× |
| sample | 16 | 2.717 | 0.785 | 3.461× | 3.461× | 1.914–10.427× |
| sample | 64 | 7.317 | 0.734 | 9.968× | 9.792× | 8.005–25.563× |
| sample | 256 | 23.415 | 0.69 | 33.958× | 34.082× | 27.592–109.668× |
| sample | 1024 | 62.099 | 0.476 | 130.33× | 108.679× | 23.446–326.758× |
| sample_cov | 4 | 2.22 | 2.503 | 0.887× | 0.887× | 0.662–1.552× |
| sample_cov | 16 | 4.455 | 0.768 | 5.802× | 5.801× | 4.341–11.05× |
| sample_cov | 64 | 11.555 | 0.78 | 14.819× | 14.792× | 11.656–35.504× |
| sample_cov | 256 | 44.64 | 0.793 | 56.286× | 42.743× | 34.955–111.185× |
| sample_cov | 1024 | 104.242 | 0.534 | 195.077× | 197.402× | 111.518–337.699× |
| difference_energy | 4 | 1.705 | 2.399 | 0.711× | 0.71× | 0.543–2.237× |
| difference_energy | 16 | 3.846 | 0.845 | 4.555× | 4.553× | 3.078–7.049× |
| difference_energy | 64 | 9.901 | 0.799 | 12.384× | 12.379× | 8.081–23.401× |
| difference_energy | 256 | 35.183 | 0.779 | 45.154× | 44.956× | 39.931–77.542× |
| difference_energy | 1024 | 86.249 | 0.649 | 132.957× | 132.539× | 68.287–178.885× |

All 24 optimized combinations improved. At width four the gate bypasses
all six functions. Separate processes showed lower medians for plain
Python in all six bypass cases. To isolate dispatch, run
`../../../../python -X weave=on bench_rolling_gate.py` to regenerate
rolling_gate.csv. Across 31 paired CPU measurements alternating guarded
and imported copies in one process, the six median paired ratios ranged
from 0.993× to 1.009×. This control excludes process startup.

### One call per fresh process

| Function | Width | Plain ms | Quiet ms | Quiet wins out of 9 |
|---|---:|---:|---:|---:|
| variance | 16 | 23.06 | 23.91 | 6 |
| variance | 64 | 20.0 | 18.33 | 5 |
| variance | 256 | 52.12 | 20.18 | 9 |
| variance | 1024 | 80.27 | 25.98 | 9 |
| covariance | 16 | 25.97 | 38.61 | 1 |
| covariance | 64 | 33.12 | 22.18 | 8 |
| covariance | 256 | 71.13 | 28.59 | 9 |
| covariance | 1024 | 96.91 | 18.9 | 9 |

Both width-256 and width-1024 statistics won all nine pairs each. Width
16 stays below the single-call trigger. Covariance was slower in eight
of nine such pairs. No general startup improvement is claimed.
