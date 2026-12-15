# Weave: When an intermediate value can disappear

A study of guarded arithmetic and representation costs in an experimental CPython compiler

## Abstract

A compiler can know the answer to an expression before it knows whether evaluating the expression is legal. In the exact arithmetic of Weave, (x / y) · y returns x for a valid, nonzero y. The program must still read y, reject malformed input and preserve division by zero. We describe how an experimental compiler separates those obligations from the work of constructing a quotient.

We evaluate a guarded rewrite in a CPython 3.16 research build. Holding the divisor fixed at 65,537, we change each numerator by one while keeping its decimal length constant. Across three runs, the rewrite speeds up the calculation by 1.15–1.25× when the original quotient is integral and by 42.28–43.80× when it forces a transition to arbitrary precision. Both cases eliminate the same arithmetic instructions. The difference is which representation the program would otherwise need.

## 1   A change of one

Consider two rows in a table. The program divides the first column by the second, multiplies by the second again and writes a JSON number. We deliberately choose a redundant calculation to isolate its cost.

$$ (x/y) \cdot y $$

| Input x | Divisor y | Exact quotient | Final JSON |
|---|---|---|---|
| 65,537 | 65,537 | 1 | 65537.0 |
| 65,538 | 65,537 | 1 + 1/65,537 | 65538.0 |

The first quotient fits in a machine word. The second needs a denominator two larger than the largest unsigned 16-bit integer. Weave can represent it exactly by transferring execution to Python’s arbitrary-precision rational arithmetic. The very next operation cancels that denominator.

What would it take to avoid the transfer? A wider denominator would move the threshold. Instead, we ask whether the consumer needs the quotient at all.

The contribution of this study is a small, reproducible experiment linking a familiar algebraic identity to a discontinuity in execution cost. It also identifies the information a compiler must retain when a value disappears. Our scope is an opt-in expression language over string fields. The experiment makes no claim that general Python division obeys this identity.

---

## 2   From serialization to arithmetic

Weave began with a question about JSON output. If a string will be escaped and copied into a larger buffer, can the encoder defer escaping until it writes the destination? A plan can retain the source and the operation to perform. This lets a later stage decide when to materialize the result.

Reading structured data poses a related question. In the integer expression quantity + (price − price), the value of price cancels. A missing price can still cause an error. Weave Core can ask an eligible input reader to validate that field without constructing the integer operand. A separate spelling requirement lets a producer retain a token such as 1.2300 when a consumer needs its original form. [1]

We checked a second property of the integer compiler by running the repository’s example. One multiplication program bound to dictionary, JSON, CSV and XML inputs and to four destinations. All 16 bindings shared the same program object and completed natively. This demonstrates reuse for one expression. The exact arithmetic experiment below uses its own compiler and accepts dictionary rows.

## 3   What the compiler proves

The numeric frontend accepts a restricted grammar of field conversions and binary arithmetic. Under the explicit exact policy, float(x) requests the mathematical value of a finite decimal string. Ordinary Python float conversion rounds to binary64. Applying the following rules to ordinary Python could change rounding, exceptions and operator dispatch.

| Exact pattern | Retained work after evaluating x |
|---|---|
| (x / y) · y or (x · y) / y | Read and validate y. Require y ≠ 0. |
| (x + y) − y or (x − y) + y | Validate y. Return positive zero if x is zero. |
| y / y | Validate y. Require y ≠ 0. Return one. |
| y − y | Validate y. Return positive zero. |

The matcher scans a postfix program and chooses disjoint occurrences. The two uses of y must refer to the same direct field. The left operand x can be a computed subtree. In the native loop, exact dictionaries with exact string keys and values allow repeated reads without invoking user code while the interpreter lock is held.

For multiplicative cancellation, a nonzero divisor contributes its sign twice. Even a negative zero in x therefore survives. Additive cancellation differs. When x is negative zero and y is one, adding and then subtracting one produces positive zero. A rewrite that simply returned x would fail this test.

---

## 4   Preserving progress and failures

Each instruction occupies two bytes. The compiler keeps the original program and replaces one word in a separate execution plan. On success the new instruction skips the redundant words. Keeping their positions lets the evaluator resume at an original instruction offset after a failed guard.

For (x / y) · y, the native loop reads x and y before testing y. If y is zero, the original evaluator resumes with both operands at division. Invalid spellings can leave the native loop earlier. If a later operation needs arbitrary precision, execution can continue with the simplified result already on the stack.

Resource limits also matter. A native slot holds a signed 64-bit coefficient, a decimal exponent bounded in magnitude by 512 and a residual denominator of at most 65,535. Either part of the corresponding fraction fits in 1,800 bits. One binary operation on two such values needs fewer than 3,602 bits even before reduction. The second operation in a matched pair restores the input value. Thus eliminating the pair cannot conceal a violation of the evaluator’s 32,768-bit rational limit in this native region. [1]

## 5   A controlled comparison

We compiled the same expression with and without rewriting in the same extension. Both plans returned JSON text. For each integer i from 1 through 512, we set y = 65,537 and compared x = iy with x = iy + 1. All 512 pairs had equal input digit counts. In the second group the numerator and divisor are coprime because any common divisor must also divide one.

| Numerator | Transfers before → after | Original ns | Rewritten ns | Speedup |
|---|---|---|---|---|
| iy | 0 → 0 | 266 | 227 | 1.154× |
| iy + 1 | 512 → 0 | 9,075 | 209 | 43.796× |
| iy | 0 → 0 | 250 | 209 | 1.199× |
| iy + 1 | 512 → 0 | 9,502 | 215 | 42.277× |
| iy | 0 → 0 | 276 | 220 | 1.254× |
| iy + 1 | 512 → 0 | 9,124 | 215 | 43.121× |

Table 1. Each pair of rows reports one process run. Times are median process CPU nanoseconds per row. Speedups aggregate paired ratios separately, so they can differ from the quotient of the displayed medians.

A second check varied y with x running from 1 to 512. The archived sweep shows 512 transfers at 65,537 and none at 65,538. The latter contains a factor of two that the decimal scale absorbs, leaving 32,769. The reduced denominator predicts the change more precisely than the size of the input. [1]

---

## 6   Evidence and limits

We reran 50,400 differential comparisons across text, CSV, JSON, binary32, binary64 and rational outputs. The suite compares results and exceptions with Weave’s Python exact evaluator. It checks signed floating-point zeros through hexadecimal output. The evaluator and compiler share some code, so agreement cannot establish correctness independently. The fixed-divisor test also has a simple mathematical oracle, namely x.

The large ratio depends on a deliberately constructed expression and a particular fallback. In an earlier control using the same executor on both sides, the measured ratios were 0.95× and 0.97×. Small changes deserve caution. The benchmark excludes compilation and does not measure workload frequency, application latency or energy. A deployment study should first count eligible expressions and actual promotions on held-out programs, then time complete applications with compilation included.

## 7   Related work and conclusion

Wadler’s deforestation removes intermediate trees in a restricted functional setting [2]. Neumann’s work on query compilation shows how producers and consumers can cooperate in generated code [3]. Partial escape analysis delays object allocation along paths where it can be avoided [4]. These approaches motivate a common question for Weave. What must remain observable at a boundary after the intermediate representation is gone?

Our example gives a concrete answer. We can eliminate an exact quotient while preserving the obligation to read its divisor and reject zero. A useful cost model should therefore consider which operations force a representation change, alongside the number of operations eliminated.

## Reproduction and references

The new paired control used a GIL-enabled CPython 3.16.0a2+dev build, GCC 14.2.0 and a Linux environment reporting AMD EPYC 9V74. Follow ALGEBRA.md at [1]. In bench_cliff.py fix y at 65537 and run offsets 1 and 0 in that order, setting x to str(y*(i+1)+offset) for zero-based i. Run three fresh processes. Each warms both plans, checks outputs against the reference, alternates six paired timings on each of four pinned logical CPUs and processes six sweeps per timing. Report the median of per-CPU median ratios. The fixed-divisor results are new to this draft.

[1] Ruach Tov Collective. [Weave Core, revision e9fc7f6](https://github.com/Ruach-Tov/cpython/tree/e9fc7f6b699111ea6d137906f8a3e0a81bfdafc8/Tools/experiments/weave_core). See ALGEBRA.md, HANDOFF.md, VALIDATION.md and algebra-cliff.csv.

[2] Philip Wadler. [Deforestation: Transforming Programs to Eliminate Trees](https://homepages.inf.ed.ac.uk/wadler/topics/deforestation.html). Theoretical Computer Science 73, 1990.

[3] Thomas Neumann. [Efficiently Compiling Efficient Query Plans for Modern Hardware](https://www.vldb.org/pvldb/vol4/p539-neumann.pdf). PVLDB 4, 2011.

[4] Lukas Stadler, Thomas Würthinger and Hanspeter Mössenböck. [Partial Escape Analysis and Scalar Replacement for Java](https://doi.org/10.1145/2544137.2544157). CGO, 2014.
