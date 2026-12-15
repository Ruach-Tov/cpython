# When should Weave distribute a product?

The [graph experiment](GRAPH.md) found cases where either direction of
the distributive law avoids promotion to arbitrary precision. The
[prover](numeric_prover.py) now uses the bounded search in equality_lab
to select a form before execution. This is opt-in, for Weave exact
arithmetic only. Ordinary Python float evaluation remains unchanged.

```python
from numeric_prover import Choice, Domain, optimize

k = 5 * 10**18
plan = optimize('(float(b)+float(c))*float(a)',
                {'a': Domain(2, 2), 'b': Domain(k, k),
                 'c': Domain(k+5, k+5115, 10)})
if isinstance(plan, Choice):
    print(plan.explain())
    run = plan.bind()
else:
    run = plan
assert run(dict(a='2', b=str(k), c=str(k+5))) == '20000000000000000010.0'
```

Here b + c exceeds the maximum signed 64-bit coefficient and ends in 5.
Doubling each term first produces multiples of ten. Removing a trailing
zero brings both products and their sum into range. Remove the stride of
10 from the declaration and the proof declines this rewrite.

## What a decision establishes

* For addition and multiplication over signed 64-bit integer fields, compare
  sorted lists of monomials, retaining multiplicities. Limit each plan to
  31 postfix words (at most 16 leaves) and each expansion to 256 terms.
  Even 256 products of 16 such inputs fit well inside the exact fallback's
  bit budget. This reasoning does not cover division or arbitrary callbacks.
* Track possible zero signs separately. At a = −4, b = −4, c = 4,
  a · (b + c) gives −0.0 while a · b + a · c gives +0.0. Require at most
  one possible zero sign across both roots unless the rational destination
  discards the sign. This sufficient test can reject safe rewrites.
* Propagate intervals and congruences. For residues r and s with moduli
  m and n (zero for constants), addition uses modulus gcd(m, n) and
  multiplication uses gcd(r·n, s·m, m·n). The powers of ten dividing
  gcd(residue, modulus) bound how much we can shrink every nonzero
  coefficient. Check decimal alignment separately for addition.
* Report native if all intermediates provably fit, promote if a spill is
  inevitable, and unknown otherwise. Select a safe native candidate when
  the original is unknown or must promote. This predicts capacity only.
* The [native guard](numeric_guard.c) validates a private row snapshot
  before invoking the candidate. Require an exact dict, exactly the expected
  string keys, and canonical ASCII integer strings satisfying each progression
  and its zero spelling. On a miss the original plan gets the original row.
  The Python guard is available by calling the Choice directly.

## Measurements

Two runs on the same host, comparing the original exact Weave graph with
guarded execution, including per-row validation. These are synthetic
development cases from the graph study, with no stock CPython comparison.

| 512-row case | Original ns/row¹ | Guarded ns/row¹ | Speedup 1 | Speedup 2 |
|---|---:|---:|---:|---:|
| Factor products | 13,649 | 440 | 30.46× | 33.33× |
| Distribute over sum | 10,125 | 582 | 17.27× | 18.41× |
| Products, out of range | 269 | 354 | 0.77× | 0.72× |
| Sum, out of range | 9,967 | 10,147 | 0.96× | 0.95× |
| Products, exact cancellation | 293 | 469 | 0.66× | 0.71× |

¹ First run. Absolute times are separate medians. Speedups are medians
of four pinned CPU medians of paired ratios. Each CPU ran all six orders
of original, direct and guarded execution after warmup, six passes per
timing using process CPU time. CPU ranges in the CSVs describe variation,
not confidence intervals. Compilation and binding cost 413–414 µs for
products and 278–283 µs for the sum, measured separately over 60 trials
per run. The Python guard pilot gave 5.23× and 3.66× on the two wins.

The product rows have b + c = 1. Their independent bounds only establish
−510 ≤ b + c ≤ 512. Factoring fits throughout, but the original can
also fit when b = 10000 and c = −10000. Both products then normalize
cheaply. This in-domain counterexample explains why even a successful
guard can lose. Both miss cases set a = 1. Test a cost policy and
adaptive backoff before considering automatic use.

[First run](numeric-proof.csv) · [Pairs](numeric-proof-pairs.csv) ·
[Repeat](repeat/numeric-proof.csv) · [Pairs](repeat/numeric-proof-pairs.csv) ·
[Python pilot](python-guards.csv) · [Pairs](python-guards-pairs.csv)

## Verification and reproduction

After the [graph build](GRAPH.md#reproduction), with the same W and PYTHONPATH,
run from this directory. Use fresh working directories for benchmark outputs.

```bash
DEST=clean bash build_numeric_guard.sh
"$W" verify_graph.py
"$W" verify_numeric_prover.py
here=$PWD
mkdir -p results
(cd results && "$W" "$here/bench_numeric_prover.py" >numeric-proof.csv)
```

Use --python for the pilot. The [checks](verify_numeric_prover.py) found
90 signed-zero disagreements in 1,000 point triples including explicit −0.
All 90 were rejected and all 910 others passed the equivalence test.
Across 800 sampled domains, 24,422 concrete paths yielded 3,460 native
predictions, 2,490 forced promotions and 18,472 unknowns. Every definite
prediction agreed with execution. Additional checks cover 455 guard
comparisons, fallback behavior and 6,144 comparisons across six destinations.
The guard also passed these prover tests under ASan and UBSan with leak
detection disabled. These tests do not constitute a formal verification.
