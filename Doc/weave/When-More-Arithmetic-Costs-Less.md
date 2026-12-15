# When More Arithmetic Costs Less

Choosing between equivalent expressions in Weave

## Abstract

Factoring a common term saves one multiplication. In a decimal evaluator, it can also create an intermediate sum that no longer fits in a machine word. We compare two ways of evaluating the same polynomial in Weave, an experimental compiler for restricted expressions in CPython. On one constructed family, factoring ran about 48 times faster. On another, expansion ran about 27 times faster. In each case only the slower form required arbitrary precision.

The freedom to choose between these forms has a limit. Among 729 small integer triples, the two forms agreed as rational numbers but produced different signs of zero in 52 cases. We derive that count and distinguish the conditions for a legal rewrite from the evidence needed to predict its cost.

## 1   The extra multiplication

In the preceding chapter, a quotient disappeared because the next operation canceled its denominator. What happens when both the product and the sum matter, and the only choice is which to compute first?

$$ F = (b + c) · a \qquad E = a · b + a · c $$

The factored form F uses one addition and one multiplication. The expanded form E uses one addition and two multiplications. A compiler that counts operations alone will always choose F. Consider the following inputs.

| Operand | Decimal value |
|---|---:|
| a | 2 |
| b | 5,000,000,000,000,000,000 |
| c | 5,000,000,000,000,000,005 |

The sum of b and c ends in 005. It exceeds the largest signed 64-bit integer and has no trailing zero to remove. Doubling either operand first produces a trailing zero. That single decimal digit changes where the evaluator can finish the computation.

We arrived at this example by studying a more familiar optimization. Before searching for alternative expressions, we wanted to compute a repeated expression only once.

---

## 2   Sharing a calculation

In one step of Gaussian elimination, two updates can use the same quotient. Our benchmark adds the two updated values.

$$ (b − (a / p) · c) + (d − (a / p) · e) $$

The ordered expression graph gives both occurrences of the quotient the same node. Two operations can share a node when the operators and their children agree in the same order. A field node identifies a particular input. The first use computes the value and the second reads it from a slot belonging to the current row. [1]

| Word | Action | Reason |
|---:|---|---|
| 3 | Compute and save a / p | The first division can still fail. |
| 8 | Read the saved quotient | Skip two loads and one division. |
| 11 | Multiply by e | Resume at the original offset. |

The order matters. A missing field or a zero divisor must still fail at the first use. The native loop runs under the interpreter lock on exact dictionaries with exact string keys and inputs. No user code runs between the eligible reads. The compiler leaves ordinary Python arithmetic unchanged.

The evaluator can save 32 values of 16 bytes each, plus a count and alignment. A successful division may switch execution from decimal arithmetic to scaled ratios. Both loops use the same saved values. If the evaluator later needs arbitrary precision, it transfers the live stack to Python at the original instruction offset. The remaining program may compute a repeated value again.

## 3   From sharing to choosing

An ordered graph recognizes a calculation it has already seen. An equivalence graph, or e-graph, can also record that different calculations represent the same mathematical expression. Equality saturation adds alternatives before a separate extraction step chooses a representative. Tate and colleagues developed this approach for optimization. The egg system later described efficient rebuilding of equivalence classes and analyses over them. [2, 3]

Our separate offline experiment starts with a · b + c · a. Commutativity exposes the common factor. Distributivity connects expansion and factoring in both directions. Four rounds produced 13 nodes in seven equivalence classes. After ignoring differences in operand order, two candidate forms remained. We timed both. The released graph compiler makes no automatic choice between them.

---

## 4   Which intermediate fits?

For the integer examples here, Weave stores a signed 64-bit coefficient and a decimal exponent. It removes trailing zeros before checking the coefficient. A wider temporary can therefore hold a product briefly even when the evaluator could not store that product directly in the next slot. Promotion means that evaluation continues in Python with arbitrary-precision rational values. [1]

### Family A   The products are expensive

For each integer i from 0 through 511, set a = 10¹⁶ + 1, b = 9,999 + i and c = −9,998 − i. The sum b + c is always one. Factoring keeps the result compact. Expansion produces at least one large coefficient that cannot shrink enough through removal of trailing zeros. Each expanded row promotes.

### Family B   The sum is expensive

Keep a = 2 and b = 5 · 10¹⁸. Set c = b + 5 + 10 · i over the same range. For the first row, the expanded plan produces these exact values.

| Operation | Value after removing trailing zeros |
|---|---:|
| a · b | 1 · 10¹⁹ |
| a · c | 1,000,000,000,000,000,001 · 10 |
| a · b + a · c | 2,000,000,000,000,000,001 · 10 |

All three coefficients fit. In contrast, the first sum in F is 10,000,000,000,000,000,005. The exact final answer fits after normalization, but the evaluator has already promoted to compute it.

| Family | Run | F (ns/row) | E (ns/row) | Faster form |
|---|---:|---:|---:|---:|
| A | 1 | 309 | 15,012 | F by 48.58× |
| A | 2 | 306 | 14,702 | F by 48.05× |
| B | 1 | 10,042 | 374 | E by 26.85× |
| B | 2 | 10,140 | 381 | E by 26.61× |

Table 1. Ratios use the displayed median CPU times. In each family the faster form promoted zero of 512 rows and the slower form promoted all 512. These are deliberately selected stress cases. The comparison measures two plans in the same evaluator and excludes the cost of finding them.

---

## 5   The sign of an exact zero

A tempting next step would be to select the cheaper expression whenever the input range predicts a promotion. One small test shows why a compiler must first check what the destination can observe.

$$ a = −4 \qquad b = −4 \qquad c = 4 $$

| Form | Evaluation | Text output |
|---|---|---:|
| Factored | (−4 + 4) · (−4) | −0.0 |
| Expanded | 16 + (−16) | 0.0 |

Weave tracks a sign separately from the rational value. Multiplication combines signs even when the magnitude is zero. Exact cancellation of opposite nonzero terms yields positive zero. Adding two zeros gives negative zero only if both are negative. Signed zero is familiar in floating-point arithmetic [4]. Here it remains observable even though no binary rounding occurs.

### Accounting for all 52 disagreements

We evaluated all triples of integers from −4 through 4. Each input zero was spelled 0. The 729 triples agreed numerically. To disagree on spelling, the result must be zero, so a or the sum b + c must be zero.

**Nonzero multiplier.** When b and c are nonzero opposites, their sum is positive zero. Factoring makes the result negative zero precisely when a is negative. Expansion cancels two nonzero products and gives positive zero. Four negative choices for a and eight ordered choices for the opposing pair give 32 disagreements. If both terms are zero, both forms agree.

**Zero multiplier.** Factoring gives negative zero when the sum is negative. Expansion gives negative zero when both terms are negative. Of the 81 ordered pairs, nine sum to zero. Symmetry divides the other 72 equally between positive and negative sums. Of the 36 negative sums, 16 have two negative terms. The remaining 20 disagree.

$$ 4 · 8 + (36 − 16) = 52 $$

We checked these two conditions against each individual triple. They identified every disagreement and no others. In all 52 cases the factored output was negative zero. This count depends on the input domain and zero spelling. It does not estimate how often the problem occurs in applications.

---

## 6   What reached the application?

We froze seven development kernels and five holdout kernels before implementing graph reuse. We knew the formulas and withheld holdout timings until the implementation was committed. This is an internal evaluation. The table compares graph reuse with the previous Weave algebra compiler, separately from the comparison of competing expressions on page 3. [1]

| Workload | Run 1 | Run 2 |
|---|---:|---:|
| Two months of interest | 1.42× | 1.37× |
| Gaussian elimination step | 1.07× | 1.08× |
| Held-out 3-by-3 Bareiss determinant | 1.26× | 1.23× |
| Full 360-month schedule | 1.02× | 1.01× |
| Construction of 32 SymPy polynomials | 0.97× | 0.99× |

The full schedule evaluates a different, one-month balance expression and also rounds and formats each row. Neither larger consumer showed a clear overall gain. On the determinant, the extra compilation time paid back after roughly 170–225 rows. All 6,144 kernel results matched the reference checks. SymPy independently verified the determinants.

## 7   Reproduction and next question

The linked artifact contains build instructions, inputs and results. Run equality_lab.py for the competing forms and bench_graph.py for reuse. The comparison in Table 1 used four pinned logical CPUs with six alternating measurements per CPU, each covering six sweeps of 512 rows. Table 1 shows separate medians. Graph ratios instead summarize paired timings across CPUs. Two runs offer limited evidence about variability. No energy measurements were taken.

The offline search alone took about 146–187 microseconds for an existing graph. A practical optimizer must prove that the destination accepts the rewrite, predict which intermediate will fit and recover the cost of making that prediction. Could a proof about trailing zeros do all the work needed to choose a plan before the first row arrives?

## References

[1] Ruach Tov Collective. [Weave Expression Graph v1. Code, results and reproduction guide](https://github.com/Ruach-Tov/cpython/blob/e71980c97bd155c7fb9ba7326242c7b9ec5b0a7d/Tools/experiments/weave_core/GRAPH.md).

[2] R. Tate, M. Stepp, Z. Tatlock and S. Lerner. [Equality Saturation: A New Approach to Optimization](https://www.cs.cornell.edu/~lerner/papers/popl09.html). POPL, 2009.

[3] M. Willsey et al. [egg: Fast and Extensible Equality Saturation](https://popl21.sigplan.org/details/POPL-2021-research-papers/23/egg-Fast-and-Extensible-Equality-Saturation). POPL, 2021.

[4] D. Goldberg. [What Every Computer Scientist Should Know About Floating-Point Arithmetic](https://docs.oracle.com/cd/E19422-01/819-3693/ncg_goldberg.html). ACM Computing Surveys, 1991. See the discussion of signed zero.
