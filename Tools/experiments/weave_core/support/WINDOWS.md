# Moving windows and a low-pass filter

Run `../../../../python -X weave=explain lowpass_demo.py` here. The unannotated
main-script function is ordinary Python.

```python
def lowpass(samples, width):
    return [sum(samples[i-width:i]) / width
            for i in range(width, len(samples)+1)]
```

With 8,192 samples and width 256, a single impulse of height 1,024
produces 256 consecutive values of 4.0. The example asserts the full
output, including the positions of both edges. It has no padding.

## Why this works

The first complete window has sum S₀. To advance one sample, remove the
outgoing sample and add the incoming sample.

    Sₖ₊₁ = Sₖ − xₖ + xₖ₊w

For m outputs, the original slices copy m·w references and their sums
visit m·w elements. The plan checks all input types, reads w elements to
initialize, and reads two per update. The demo eliminates 7,937 slices
containing 2,031,872 references in total over the run. No individual slice
ever needed that much storage. Both versions allocate the output list.
The rolling plan uses a constant number of auxiliary integers whose bit
length depends on the input.

The compiler checks both range and slice bounds. It recognizes unit-stride
starts at zero or exclusive stops starting at the width, with or without
the last complete window. It accepts a list comprehension or a loop that
appends to a fresh list. The two positional parameters are the sequence
and the width. A sum may be returned directly or divided by the width
using / or //. Input samples must be exact integers in a stable, exact
list or tuple. The intermediate sum remains an arbitrary-precision integer.
Each division uses the original Python operator. A float output therefore
does not feed its rounding error into the next window.

This experiment assumes trusted scripts and ordinary builtins. Rebound
range, len or sum names, unsupported bounds, custom types and floating
inputs retain the original body. Floating-point sums in successive
overlapping windows cannot generally be recovered by subtracting a
previously rounded term. There is no approximate mode here.

## Cost and validation

The quiet native gate skips widths below 16 and requires at least 32
samples beyond the width. It accumulates an estimate of w·(n−w+1)
sample visits across eligible calls, capped at 524,288 before loading
the compiler. The estimate overcounts by one window when the final
window is omitted. Explain mode analyzes immediately. The thresholds
are empirical and may differ on other machines.

Commit e9cf2ce froze 72 whole-output fingerprints before implementation.
All matched in plain, quiet and explain modes. Explain executed 30 rolling
plans. The remaining cases include stride, negative-start slices, float
samples and cost bypasses. The pilot admitted widths from four upward.
At width four, lowpass and forward had wall-time ratios of 0.86× and
0.85×. We raised the cutoff after seeing those data. The final sweep
is a retest on the same synthetic cases, not a blind holdout. The two
pilot CSVs record wall time only. The revised harness also matches
batch lengths for bypass cases and records warm CPU time.

To reproduce the final sweep from a built checkout, keep assertions
enabled. The benchmark overwrites windows.csv and windows_startup.csv.

```sh
sha256sum -c windows.freeze
../../../../python -m unittest check_windows check_triangles check_moments check_explain
../../../../python bench_windows.py
```

## Results on 8,192 integer samples

These are local measurements of this development interpreter with no
switch and with quiet Weave. Seven randomized process pairs ran all
six functions after specialization. The wall times include creating and
discarding each output list. Ratios divide the medians. The CPU range
shows the min and max of seven paired ratios, not a confidence interval.
The shared host exhibited substantial timing variability.

| Low-pass width | Plain ms | Quiet ms | Wall ratio | CPU ratio | CPU range |
|---:|---:|---:|---:|---:|---:|
| 16 | 2.044 | 1.344 | 1.52× | 1.52× | 1.41–2.20× |
| 64 | 5.186 | 1.364 | 3.80× | 3.13× | 2.87–6.11× |
| 256 | 12.721 | 1.353 | 9.40× | 9.40× | 8.78–20.53× |
| 1024 | 51.723 | 1.016 | 50.90× | 43.82× | 19.29–73.11× |
| 4096 | 126.348 | 0.704 | 179.37× | 167.14× | 78.18–209.81× |

All 30 eligible warm combinations improved by median wall time.
At width 256 the six ratios ranged from 9.40× to 22.97×.
The number of outputs falls as width increases.

Fresh processes compute one low-pass result with no printing. The
11 pairs per width include launch, inputs, one call and exit.

| Width | Plain ms | Quiet ms | Quiet wins |
|---:|---:|---:|---:|
| 4 | 20.10 | 21.18 | 3 |
| 64 | 27.57 | 34.98 | 4 |
| 256 | 52.42 | 28.09 | 10 |
| 1024 | 99.49 | 45.16 | 11 |
| 4096 | 343.72 | 55.66 | 11 |
| 8192 | 42.00 | 37.95 | 7 |

At width 64 a single call accrues 520,256 visits and stays below the
quiet compilation threshold. The smaller fresh runs do not establish a
benefit. In separate warm processes even bypassed lowpass widths 1 and 4
gave ratios of 0.70× and 0.79×. To isolate the gate, run
`../../../../python -X weave=on bench_window_gate.py`. It alternates an
imported plain function with an identical guarded main-script definition
in one process, recording 31 CPU-time pairs per case in window_gate.csv.
Median paired lowpass ratios at widths 1, 4 and 8192 were 1.002×, 0.996×
and 0.996×. The history case with zero outputs at width 8192 incurred
a measurable median 35 ns penalty (0.90×). The gate still costs time
when the body has almost nothing to do.
