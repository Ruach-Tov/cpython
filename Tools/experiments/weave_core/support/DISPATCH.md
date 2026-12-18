# Choosing when to enumerate

The compiler now compares estimated warm execution costs once at translation.
It counts matrix reads, generator expressions, additive updates and distinct
permutation positions visible within a term. Independent summands contribute
their maximum width. For example, a polynomial using two positions in one
term and a third in another has estimated width two. This is a syntax-based
proxy. It can miss aliases, nested ranges and the cost of large integers.

The direct estimate scales with n! and the local one includes n falling k
for estimated width k. The first size where direct cost is at least 1.25
times estimated local cost becomes the crossover. Estimation stops at seven.
From eight onward always try reduction, subject to the existing guards.
The estimate can only choose whether to try the optimization. It never
authorizes a transformation.

    g = compile_source(source)
    print(g.model, g.crossover)
    result = g(matrix)
    print(g.trace)

A direct choice only checks the outer built-in type and size before executing
the original function. A rejected transformation reports original. Use
compile_source(source, automatic=False) to exercise the guarded reduction
even at small sizes. This switch controls the experiment only. The compiler
still executes trusted source and requires the contract in README.md.

## Measurement

Run python3 verify_dispatch.py and python3 bench_dispatch.py from this directory.
The benchmark writes dispatch.csv and prints median paired ratios of source
to automatic, forced to automatic, and source to forced times, in that order.
It rotates the three paths over nine rounds at each size with seed 1234 on
CPython 3.12.16 x86-64. It excludes translation, includes per-call planning,
and checks exact agreement. Timing dispersion is visible in the raw rows.

| First size attempting reduction | Synthetic workloads |
| --- | --- |
| 5 | mean, portfolio, tournament, seating, treatment, pooling |
| 6 | variance |
| 7 | polynomial, motif |
| Never | asymmetric control |

Among the 45 eligible workload-size pairs from 4 to 8 the selected path agreed
with the faster median paired source/forced ratio in 44. The exception was
polynomial at six, where forced reduction achieved 1.096x and the model
preferred direct. At four the automatic wrapper retained 0.925–0.998x source
speed across the nine eligible cases. At eight the range was 6.52–695.85x.
The unsupported control retained 0.873x source speed at four.

Weights are heuristics informed by the earlier timings and refined on this
same ensemble. This is a development result, with no new blind holdouts.
There is no online learning. Small direct calls still pay a wrapper cost,
and one-shot use can be dominated by compiling the source.
