# Profiling and correcting the fixed-decimal float32 regression

This experiment extends [affine fusion](../fusion/README.md) at fc2f00c.
The original comparison found 0.873× for the fixed decimal transform
against native arrays v1 plus two in-place NumPy operations. A fresh
[paired run](base-summary.csv) reproduced it at 0.891×. Parsing alone
was 0.833×. The extra time was already present before multiply-add.

## CPU samples

We collected program counters on CPU 2 with SIGPROF for eight process
CPU seconds per transform. The profiler resolves inlined source lines
with addr2line. The .text sections of the v1 and initial profiling
builds matched their earlier timed objects byte for byte. Counts are
sample shares, not instruction latencies. Sampling can land on the
instruction following a long operation.

| Location | v1 | Initial fusion | Revised fusion |
|---|---:|---:|---:|
| csv_matrix | 840 | 756 | 816 |
| parse_cell | 545 | 540 | 648 |
| fixed32 | 0 | 179 | 0 |
| emit_matrix | 342 | 346 | 359 |
| Outside extension | 200 | 82 | 99 |
| All samples including other functions | 1,988 | 1,971 | 1,987 |

[Profiles](sample_fixed.py) · [v1](v1.csv) · [initial](initial.csv) · [revised](cursor.csv)

The exact ratio helper accounted for 9.1% of initial samples. Of these,
56 were at offset 0x420c, immediately after the unsigned divide at
0x4209. Six fractional digits mean that the original conversion switched
to integer ratio rounding when the magnitude of the scaled mantissa
exceeded 2²⁴. That affected 6,036 of the 16,000 fixed-point features,
even though none had a binary64 estimate on a binary32 midpoint.

## Why the midpoint check is sufficient

The [conversion patch](fixed.patch) covers the existing bounded decimal
path. In this range x is zero or a normal binary32 magnitude. With a
fractional part, both the decimal mantissa and power of ten are exact
in binary64. For expanded integers the divisor is one. Thus the estimate
is x rounded once to binary64, under the parent's nearest-even assumptions.

Every midpoint between adjacent binary32 values in this range is exactly
representable in binary64. Rounding x to binary64 cannot cross a midpoint.
If the estimate is strictly on one side, the exact value must be on that
side too. In that case narrowing the estimate yields the correctly rounded
binary32 value. If the estimate is a midpoint, its low 29 significand
bits are a one followed by 28 zeros. Recompute from the original integer
ratio, including the tie-to-even decision. Never use an ambiguous estimate
to pick a side. Longer tokens and values outside the bounded range retain
the previous conversion or replay paths. FMA semantics are unchanged.

[New tests](verify_midpoint.py) construct 1,536 non-ties that become ties
when rounded to binary64. Naive narrowing gets 768 wrong. The guarded
path and rational reference matched all 8,946 tokens per producer,
including both signs, true ties and expanded exponents. The CSV path
also checks shuffled fields, duplicate headers, dropped rows, missing
cells, 32 requested fields and plans without text fields.

A second [CSV change](cursor.patch) keeps the next requested physical
column in a local variable and updates it only at a match. This reduces
indexing in the inner loop. It had a smaller, less consistent effect than
the midpoint check.

## Paired timings

The workload reads a 1,000-row, 40-column CSV into 16 features and a
label. The transform includes per-column scale and bias. Powers of two
keep products exact for these inputs. Workers check SHA-256 digests of
both plain and transformed results before timing. v1 uses NumPy in-place
multiply and add. Initial and revised fusion perform native FMA.

| Fixed float32 | Initial vs v1 | Revised vs v1 | Revised vs initial |
|---|---:|---:|---:|
| Parse, full sweep | 0.854× | 1.059× | 1.223× |
| Transform, full sweep | 0.879× | 1.181× | 1.229× |
| Parse, repeat | 0.825× | 1.007× | 1.191× |
| Transform, repeat | 0.887× | 1.054× | 1.193× |

Against initial fusion, the five CPU medians for the fixed transform
ranged from 1.090× to 1.462× in the sweep and 1.068× to 1.274× in the
repeat. Against v1 both ranges included parity. The evidence is stronger
for recovering the regression than for a reliable advantage over v1.

| Transform in full sweep | Revised vs v1 | Revised vs initial |
|---|---:|---:|
| Fixed float32 | 1.181× | 1.229× |
| Fixed float64 | 1.078× | 1.036× |
| Early filter float32 | 1.118× | 1.028× |
| Early filter float64 | 1.056× | 0.994× |
| Late filter float32 | 0.962× | 0.954× |
| Late filter float64 | 1.060× | 1.058× |
| Scientific float32 | 1.828× | 1.364× |
| Scientific float64 | 1.033× | 0.975× |

Early and late retain 10% of rows. Other cases retain all rows. Ratios
are reference CPU time divided by candidate CPU time. Each case uses
persistent processes and randomizes order within each pair or group.
We time four calls per observation, 18 rounds per CPU in the full sweep,
32 for the focused runs. Reported values are medians of five per-CPU
medians on one shared Linux x86-64 host. Ranges are descriptive, not
confidence intervals. Small differences and different code layouts can
affect either direction. The late-filter float32 slowdown warrants
repetition before making claims about that workload.

[Midpoint check alone](guard-summary.csv) · [Additional CSV change](cursor-summary.csv) ·
[Full sweep](full-summary.csv) · [Repeat](repeat-summary.csv)

## Reproduce

Build the parent fusion and arrays experiments first. Use the same W
environment variable for the GIL CPython executable. Run these commands
from this directory with Python 3.12, NumPy, GCC and binutils installed.
The profiling run needs x86 FMA support and access to CPUs 1–5.

```sh
sh check.sh
sh measure.sh
```

The default build includes both changes. VARIANT=initial or VARIANT=guard
selects the original or midpoint-only version. The public experimental
Matrix API and numeric contract are unchanged.
