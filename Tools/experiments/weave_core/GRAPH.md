# Ordered expression graphs and an offline equality experiment

[Fixtures frozen at e57f1be](https://github.com/Ruach-Tov/cpython/commit/e57f1be95837255a9175fcc1feaf05d7e80e6eec) ·
[Graph frozen before holdout timing at a64ec12](https://github.com/Ruach-Tov/cpython/commit/a64ec128dcbeeb707c0d87a820b79fa6d1e9ecc8)

## Reuse without changing evaluation order

The [frontend](expression_graph.py) interns ordered nodes. Two operations
share a node only if their operators and ordered children match. The
compiler marks the first completed occurrence for saving and replaces a
later occurrence with a read of that slot, preferring the longest available
subtree. Skipped words stay in place for continuation offsets.

```python
import expression_graph as graph
p = graph.compile_numeric(
    '(float(b)-float(a)/float(p)*float(c))+(float(d)-float(a)/float(p)*float(e))',
    policy='exact')
print(graph.explain(p))
```

The Gaussian step saves the quotient at word 3 and reuses it at word 8.
The [native loops](graph.patch) share up to 32 row-local 16-byte slots
(512 bytes of payload plus a count and alignment). One opcode bit requests
a save and a reuse word carries the slot and skip distance. Both decimal
and ratio execution save only successful results. On a Python continuation,
the original suffix runs against the live stack and may recompute later
occurrences. Neither values nor references are cached across rows.

Matching is restricted to the exact policy and a GIL-held native loop with
exact dictionary and string checks. The first occurrence retains validation
and exception order. Unsupported operands exit before sharing. Plans
already simplified by [guarded algebra](ALGEBRA.md) retain that evaluator.
The general compiler is unchanged. This is a separate opt-in entry point.

## Evaluation

[Development](graph-development.csv) · [Holdout](graph-holdout.csv) ·
[Repeat development](repeat/graph-development.csv) ·
[Repeat holdout](repeat/graph-holdout.csv)

[The harness](bench_graph.py) compares the pre-graph algebra compiler with
graph compilation on the same GIL-enabled CPython 3.16 build. The twelve
512-row fixtures are authored arithmetic kernels. Holdout timings were
withheld until the compiler was frozen. The formulas were visible and
[oracle outputs](math-baseline.txt) were checked before graph development.
This is an internal split. Independent external validation is still needed.

| Kernel | Set | Speedup, two runs |
|---|---|---:|
| Two months of interest | Development | 1.416× / 1.366× |
| Ledger | Development | 1.238× / 1.260× |
| Unit conversion | Development | 0.984× / 0.985× |
| Polynomial | Development | 1.223× / 1.205× |
| Squared deviations | Development | 1.307× / 1.341× |
| Gaussian step | Development | 1.074× / 1.076× |
| Invoice control | Development | 0.972× / 0.991× |
| Bareiss 3×3 determinant | Holdout | 1.256× / 1.232× |
| Model feature to binary32 | Holdout | 1.046× / 1.020× |
| Symbolic coefficient | Holdout | 1.074× / 1.024× |
| Weighted mean | Holdout | 1.037× / 1.062× |
| Precision control | Holdout | 0.983× / 0.985× |

Each warmed process used four pinned logical CPUs, eight alternating pairs
per CPU and six sweeps per observation. Ratios are medians of per-CPU
median paired process CPU time ratios. CPU extrema are descriptive.
Raw observations are in the adjacent -pairs.csv files. Controls with no
repeated nodes use the original evaluator. Small fluctuations, including
slowdowns, matter when interpreting gains of a few percent.

Compilation is measured separately in batches of 80, always baseline first.
For Bareiss, the extra 32.87 and 24.44 microseconds divided by 146 and 147
nanoseconds saved per row give approximate break-even counts of 226 and
167 rows rounded up. These estimates are sensitive to timing noise.

[Consumer tests](graph_consumers.py) verified a complete 360-row amortization
table against Decimal, all 512 determinants against SymPy 1.14 and the
roots of 32 constructed rational polynomials. The schedule uses a one-month
balance formula, distinct from the two-month interest kernel. The warmed
in-memory schedule took 1.021× / 1.006× baseline speed and constructing 32
SymPy polynomials took 0.965× / 0.987×. CPU ranges include parity or touch it
at reported precision. There is no clear application-level win here.
[Results](graph-consumers.csv) · [Repeat](repeat/graph-consumers.csv)

All 6,144 rows matched independent Fraction formulas, the exact evaluator
and frozen digests. Binary32 expectations use exact dyadic inputs checked
for binary64 representability before rounding. [Graph tests](verify_graph.py)
passed 30,000 additional generated comparisons over six sinks and checks of
slot bounds, continuation, negative zero and malformed instructions. The
same checks passed under ASan and UBSan on the new extension with leak
detection disabled. No energy measurements were taken.

## Should we saturate now?

[The offline lab](equality_lab.py) uses union-find, congruence rebuilding,
commutativity and bidirectional distributivity over formal sums and products.
It caps creation at 128 nodes, eight rounds and 64 extracted forms per
class. It found two forms modulo commutativity in four rounds, with 13
nodes and seven classes. Median exploration time was 146–187 microseconds
per already built input DAG, excluding candidate compilation and execution.
The lab times both alternatives. There is no automatic runtime selector.

| Constructed inputs, i = 0 through 511 | Factored (ns) | Expanded (ns) |
|---|---:|---:|
| a = 10^16 + 1, b = 9999+i, c = −9998−i | 309 / 306 | 15012 / 14702 |
| a = 2, b = 5·10^18, c = b+5+10i | 10042 / 10140 | 374 / 381 |

The factored form is (b+c)·a and the expanded form is a·b+a·c.
In the first family the large products force promotion before cancellation.
In the second the sum is too large for the coefficient. Multiplying by two
first produces trailing decimal zeros, which the normalizer absorbs.
Every slower plan promoted on all 512 rows. Every faster plan stayed
native. Times are medians across four CPUs and six alternating orders
per CPU, with six sweeps per observation. These are selected stress cases.
[Results](equality-results.txt) · [Repeat](repeat/equality-results.txt)

On the integer cube from −4 to 4, all 729 triples agreed numerically but
52 differed in the sign of zero. At (−4,−4,4), factoring returns −0.0 and
expansion returns +0.0. Even exact rational equivalence cannot license this
rewrite in Weave without additional proofs. Signed zero, operand validation
order and intermediate resource budgets must be protected before a compiler
can choose among these forms.

## Reproduction

Follow the Core build instructions with an absolute W, GCC or Clang with
128-bit integers and the C decimal accelerator available. Use fresh output
directories for repeats. SymPy is optional except for graph_consumers.py.

```bash
bash build.sh
export PYTHONPATH="$PWD/clean:$PYTHONPATH"
DEST=progressive PROGRESSIVE=1 bash build_ratio.sh
DEST=algebra_native PROGRESSIVE=1 ALGEBRA=1 bash build_ratio.sh
DEST=graph_native PROGRESSIVE=1 GRAPH=1 bash build_ratio.sh
"$W" math_reference.py | diff - math-baseline.txt
"$W" verify_graph.py
"$W" bench_graph.py >graph-development.csv
"$W" bench_graph.py --holdout >graph-holdout.csv
"$W" graph_consumers.py >graph-consumers.csv
"$W" equality_lab.py >equality-results.txt
```
