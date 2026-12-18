# Summing over earlier observations

Run `../../../../python -X weave=explain triangle_demo.py` from this directory.
Each index visits exactly its predecessors. Reversing the data preserves
the squared gap and negates the cubed gap. This difference determines which
linear-time algorithm Weave derives.

## Symmetric polynomials

For a polynomial F with F(x,y) = F(y,x), each off-diagonal index pair
contributes twice to the full square. Subtract the diagonal and divide by
two. Equal observations at different indices still count.

    Mₖ = Σᵢ xᵢᵏ                     M₀ = n
    F(x,y) = Σₐᵦ cₐᵦ xᵃ yᵇ
    Σᵢ Σⱼ<ᵢ F(xᵢ,xⱼ) = Σₐᵦ cₐᵦ (Mₐ Mᵦ − Mₐ₊ᵦ) / 2

Weave checks symmetry after expanding the expression. It combines the
diagonal coefficients by degree before requesting powers. The division
is exact on the complete numerator. For squared differences the diagonal
vanishes and the result is n M₂ − M₁².

## When order matters

Let Pᵦ(i) be the sum of bth powers strictly before i. A row contributes
Σₐᵦ cₐᵦ xᵢᵃ Pᵦ(i). Updating the prefixes **after** that contribution excludes
the diagonal. P₀(i) counts earlier observations. For cubed differences
the contribution is i xᵢ³ − 3 xᵢ² P₁(i) + 3 xᵢ P₂(i) − P₃(i).
A full square cancels these terms across opposite orientations. A strict
triangle retains one orientation and can give a nonzero answer.

Both plans use a bounded number of accumulators at degree six and linear
arithmetic work. Integer sizes can grow. The main-script experiment accepts
the generator and accumulator shapes in triangle_cases.py with the exact
bounds range(len(xs)) and range(i). It checks global bindings for range,
len and, where applicable, sum at runtime. The stable-input and trusted
builtin assumptions in [MOMENTS.md](MOMENTS.md) apply. Quiet mode shares
the square's n² scheduling estimate, which overestimates triangle size.
The estimate controls when analysis starts. It never enters the result.

## Reproduction

From this directory in a built checkout, with assertions enabled, run

```sh
sha256sum -c moments.freeze
../../../../python -m unittest check_triangles check_moments check_explain
../../../../python bench_moments.py --triangles
```

The last command replaces triangles.csv and triangles_startup.csv. The
fixture and plain answers were frozen at 335d74b before implementation.
The last four eligible examples were reserved synthetic workloads within
the grammar. They are not independent third-party programs.

All 44 answers agreed in plain, quiet and explain modes. Explain reported
16 symmetric and 12 prefix reductions. Inclusive bounds, filtering, raw
index terms and floating-point values ran the original body.

### Repeated calls at 1,024 elements

Same development interpreter with no switch versus quiet Weave. Times
include guards after warmup. Speedup divides medians of nine batches
across three process pairs. Ranges show individual batch ratios.
Batches share processes and these ranges are not confidence intervals.

| Case | Plan | Plain ms | Quiet µs | Speedup | Range |
|---|---|---:|---:|---:|---:|
| dispersion | symmetric | 35.238 | 76.65 | 459.74× | 411.7–495.2× |
| exposure | symmetric | 28.419 | 75.84 | 374.73× | 298.4–408.9× |
| drift | prefix | 23.139 | 249.85 | 92.61× | 86.9–101.4× |
| fourth_gap | symmetric | 38.946 | 190.63 | 204.30× | 181.7–212.6× |
| kernel | symmetric | 50.945 | 257.79 | 197.62× | 176.4–207.7× |
| response | prefix | 45.131 | 637.85 | 70.76× | 69.7–88.6× |
| skew | prefix | 38.778 | 581.15 | 66.73× | 57.9–71.7× |

### One squared-gap call per fresh process

Medians include interpreter launch, parsing, calculation and exit without
printing. Each size uses 15 pairs in randomized order after a warmup pair.

| Items | Plain ms | Quiet ms | Quiet wins |
|---:|---:|---:|---:|
| 32 | 11.08 | 11.42 | 6 |
| 128 | 12.32 | 12.09 | 8 |
| 256 | 13.28 | 13.49 | 8 |
| 512 | 21.59 | 14.81 | 14 |
| 1024 | 49.76 | 15.53 | 15 |
