# The Cost of Choosing

When should Weave search for a better calculation?

## Abstract

We found a way to evaluate an exact integer cubic in 217 nanoseconds per row. Then we had to decide how many rows would justify finding it. The answer changed when a profile revealed that much of the saving was available without changing the polynomial.

Weave, an experimental compiler in CPython, chooses among direct evaluation, fused input processing and algebraic search. It beat our previous scheduler on eight synthetic holdouts. Against direct execution, results ranged from a loss on 24 rows to a twentyfold gain on a weighted sum.

## 1   One polynomial, three decisions

Can a proof about trailing zeros settle the choice of a calculation before the first row arrives? It can tell us whether an intermediate fits in a machine word. It cannot tell us how many times we will use it.

$$ P(x) = a · x³ + b · x² + c · x + d $$

Weave stores equivalent expressions together in a graph, so that factoring one term leaves the expanded version available [1–3]. Repeated factoring rediscovered Horner’s form without a rule for cubics.

$$ H(x) = ((a · x + b) · x + c) · x + d $$

Both forms fit in native arithmetic for coefficients from 1 to 99 and arguments from 1 to 100. We held those bounds fixed and varied the batch size.

| Rows | Selected plan | Arithmetic | vs direct |
|---:|---|---|---:|
| 32 | Direct | Expanded | 0.887–0.897× |
| 512 | Fused inputs | Expanded | 0.842–0.900× |
| 8,192 | Fused inputs | Expanded | 1.098–1.141× |
| 262,144 | Search and fuse | Horner | 1.138–1.152× |

Table 1. Fresh batches [6]. Ratios divide direct time by selector time. Longer batches repeat references to the same 512 rows. Each range spans three process runs.

At 32 rows the selector chose direct execution and still lost to it. The baseline already knew which function to call. How did the middle option enter the picture?

---

## 2   A guard that had already done the work

Our first measurements seemed to settle the matter. The expanded cubic took 285 ns per row and Horner’s form took 255 ns. Checking that each input satisfied the assumptions behind the rewrite brought Horner’s time to 400 ns [4]. We had spent 145 ns to save 30.

We sampled the running program. The guard read each field as an integer and checked its bounds. Farther down the very same path, the general decimal parser read the digits again. Between those two readings we found code copying a dictionary.

| Sample location | Earlier guard | Fused guard |
|---|---:|---:|
| Integer domain reader | 89 | 95 |
| General decimal parser | 71 | 0 |
| Unicode key lookup routine | 88 | 0 |
| Dictionary key cloning | 42 | 0 |
| All locations, including those omitted | 995 | 1,000 |

Table 2. Same-build profiles of guarded Horner evaluation [5]. We sampled instruction locations for four CPU seconds per path on one pinned Linux x86-64 thread. A sample count measures neither calls nor rows.

What should a successful guard return? We had treated the answer as a truth value. By the time the guard could say yes, it also knew the numbers.

We changed the guard to put each validated number in the 16-byte representation the evaluator already used. A small table built when the program is bound maps field names to operand slots. The reader checks key equality even when hashes collide. It can accept keys in any order, remove trailing decimal zeros and retain the sign of zero. Once all fields pass, the evaluator can start with those operands. A miss sends the original row to the original plan.

### The control that changed the experiment

We then fed those same operands to the expanded cubic. In one warm run, direct evaluation took 273 ns, the expanded cubic with fused inputs took 238 ns and fused Horner took 217 ns. These medians come from a new comparison in one build [5]. They exclude compilation and binding.

$$ (273 − 238) ns = 35 ns \qquad (238 − 217) ns = 21 ns $$

Of the 56 ns separating the endpoints, 35 were available before we had done any algebra. We had built the middle plan as an experimental control. It earned a place in the compiler.

---

## 3   What is a search worth?

Suppose we already know how to feed validated operands to the original program. We can also spend time searching for a shorter program. If search and proof add a fixed cost S and the rewrite saves t nanoseconds per row beyond fusion, the rewrite earns back its cost after N rows when

$$ N · t > S. $$

Take the cubic’s estimated search cost of 5.415 ms. At 56 ns per row, the first profitable batch would contain 96,697 rows. At 21 ns it would contain 257,858. Both calculations use the same measurements. Only the second gives the search credit for what it adds to the best alternative already in hand.

These are illustrative thresholds. The selector must make its decision before it has a candidate to time. Running the search to find out whether to run the search would consume the very budget we are trying to protect.

### A forecast cheap enough to use

For a supported list or tuple of at least 96 rows, Weave probes eight positions, increasing to sixteen at 1,024 rows. It divides the batch into equal strata and varies the position within each by a deterministic rule. The probe runs the original native arithmetic only far enough to tell whether it would need arbitrary precision. It stops before paying for that conversion [6].

The selector estimates search cost at 15 microseconds times the square of the program length in postfix words. It discounts the first observed promotion. Each additional promotion contributes twice the word count in microseconds, capped at 40. If there are at least two repeated field references, each contributes 6 ns per accepted sample. We scale the combined savings by the ratio of batch size to sample size.

The cubic has 19 words and five repeated references. Every sampled row passes. None promotes. The model therefore allows 30 ns per row, with the following consequences.

| Batch | Forecast saving | Search cost estimate | Search? |
|---|---:|---:|---|
| 8,192 rows | 0.246 ms | 5.415 ms | No |
| 262,144 rows | 7.864 ms | 5.415 ms | Yes |

Table 3. The cubic’s forecast assumes that every sampled row passes without promotion.

If search yields no usable rewrite or costs too much to attempt, fusion remains available from 384 rows onward when at least seven eighths of the sample pass and none promotes. Otherwise the selector uses the direct path. Short and unsized inputs skip sampling.

The 30 ns estimate exceeds the 21 ns we measured in the warm example. That discrepancy matters most near the threshold. We will see it again in the longest batch.

---

## 4   Sixteen convincing rows

A second fixture gives the selector a much stronger reason to search. Two measurements nearly cancel. Both carry the same large weight, and a small bias is added to their sum.

$$ R = w · x + y · w + b \qquad R′ = w · (x + y) + b $$

Here the weight is 10,000,000,000,000,001. The first measurement lies between 9,910 and 10,090, the second between −10,090 and −9,910, and the bias between 1 and 999. The two separate products have magnitudes near 10²⁰. Unless enough trailing zeros can be removed, their coefficients overflow the native representation.

Adding the measurements first leaves a number between −180 and 180. Even at the worst endpoint, the absolute result is bounded by

$$ 180 · 10,000,000,000,000,001 + 999 = 1,800,000,000,000,001,179. $$

That fits in a signed 64-bit integer. All sixteen probes of the original fixture reported promotion. Weave chose the factored form. Across three runs the complete 1,024-row batch ran 17.41–20.44 times as fast as direct execution.

### Giving the selector the wrong evidence

We kept the sixteen sampled rows exactly as they were. On every other row we changed the weight to 1. The selector saw precisely the same evidence and chose precisely the same rewrite. Its assumption about the weight now failed on 1,008 of 1,024 rows.

Every result still matched the original exact program [7]. We tested correctness here. The twentyfold result above belongs to the unmodified fixture. In a separate check, independent integer formulas supplied expected values for all 36,888 unmodified holdout rows.

### Three questions with different standards of evidence

**Is the rewrite valid?** An independent prover reconstructs the polynomial, checks the sign of zero and bounds the native coefficients. Even equal polynomials can print different zeros. With a = −4, b = −4 and c = 4, the factored product a · (b + c) gives negative zero where a · b + a · c gives positive zero. Each row must satisfy the assumptions of the proof.

**Will it run faster?** Avoiding a large intermediate gives us a reason to expect a saving. The frequency of that intermediate depends on the data.

**Is it worth finding out?** The batch must offer enough potential savings to pay for discovering and proving the alternative. We allow the sample to settle this last question. We never allow it to settle the first.

---

## 5   How often did the choice pay?

We fixed eight synthetic holdouts, then froze the policy before timing them [6]. Each trial included compilation, selection, any search, binding and production of the complete result list. We excluded imports, fixture generation and output comparison.

| Holdout | Rows | Choice | vs direct | vs prior |
|---|---:|---|---:|---:|
| Tiny calibration | 24 | Direct | 0.75–0.87× | 1.06–1.15× |
| Calibration | 8,192 | Fused | 1.07–1.28× | 1.30–1.42× |
| Numeric spelling drift | 8,192 | Direct | 0.94–0.99× | 1.20–1.23× |
| Scaled residual | 1,024 | Rewrite | 17.41–20.44× | 1.63–1.75× |
| First 40 expensive | 1,024 | Direct | 0.97–1.01× | 1.14–1.20× |
| Last 424 expensive | 1,024 | Rewrite | 8.54–9.02× | 2.10–2.15× |
| Rare promotions | 1,024 | Direct | 0.94–1.01× | 1.20–1.27× |
| Bilinear interpolation | 16,384 | Fused | 1.11–1.14× | 1.22–1.27× |

Table 4. Values above one favor the selector. Direct runs the original native plan. Prior uses our earlier dynamic scheduler. Ranges span three hash seeds. Each run reports the median of ten paired thread CPU ratios, rotating five strategies on two pinned CPUs. The ranges are descriptive, without confidence estimates.

The selector beat its predecessor on all eight workloads. It also missed a profitable search when only the first 40 rows were expensive. One sampled promotion was all it saw, and our discount erased it. Eager search won that comparison in all three runs.

Return to the 262,144-row cubic. The selector beat direct execution three times. Against fusion alone it lost twice, taking 69.05 versus 68.10 ms and 61.98 versus 60.03 ms. It won the third run, 65.93 versus 68.06 ms. We cannot claim a consistent return on search here.

These results concern opt-in exact integer polynomials on a GIL build of Weave. They establish no speedup for ordinary Python floats. A useful next experiment would give the compiler a stream of small batches. How long can it reuse a decision before changing data make another look worthwhile?

## References and experimental record

[1] R. Tate et al. [Equality Saturation: A New Approach to Optimization](https://www.cs.cornell.edu/~lerner/papers/popl09.html). POPL, 2009.

[2] M. Willsey et al. [egg: Fast and Extensible Equality Saturation](https://popl21.sigplan.org/details/POPL-2021-research-papers/23/egg-Fast-and-Extensible-Equality-Saturation). POPL, 2021.

[3] Ruach Tov Collective. Weave, revision 72750fb. [Bounded search](https://github.com/Ruach-Tov/cpython/blob/72750fb9f353e80bbc36e9fdb3afd3e53e42f14e/Tools/experiments/weave_core/EGRAPH.md) and [numeric proof](https://github.com/Ruach-Tov/cpython/blob/72750fb9f353e80bbc36e9fdb3afd3e53e42f14e/Tools/experiments/weave_core/NUMERIC_PROVER.md).

[4] [Initial cost trial](https://github.com/Ruach-Tov/cpython/blob/72750fb9f353e80bbc36e9fdb3afd3e53e42f14e/Tools/experiments/weave_core/COST.md).   [5] [Operand profiles and methods](https://github.com/Ruach-Tov/cpython/blob/72750fb9f353e80bbc36e9fdb3afd3e53e42f14e/Tools/experiments/weave_core/OPERANDS.md) and [warm medians](https://github.com/Ruach-Tov/cpython/blob/72750fb9f353e80bbc36e9fdb3afd3e53e42f14e/Tools/experiments/weave_core/operand1/times.csv).

[6] [Batch study and reproduction](https://github.com/Ruach-Tov/cpython/blob/72750fb9f353e80bbc36e9fdb3afd3e53e42f14e/Tools/experiments/weave_core/TIERS.md) and [selector](https://github.com/Ruach-Tov/cpython/blob/72750fb9f353e80bbc36e9fdb3afd3e53e42f14e/Tools/experiments/weave_core/tier_plan.py).   [7] [Misleading sample and exception tests](https://github.com/Ruach-Tov/cpython/blob/72750fb9f353e80bbc36e9fdb3afd3e53e42f14e/Tools/experiments/weave_core/check_tier_streams.py).
