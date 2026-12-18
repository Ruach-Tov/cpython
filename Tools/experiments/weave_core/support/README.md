# Weave Support

[Rolling moments](ROLLING.md) combines polynomial expansion with window updates for variance and covariance.

[Moving windows](WINDOWS.md) derives a running sum for integer signals and moving averages.

[Triangular iteration](TRIANGLES.md) derives diagonal corrections and running sums for ordered data.

[Pairwise integer polynomials](MOMENTS.md) shows how Weave derives and explains linear-time power sums.

[Explain mode](EXPLAIN.md) runs the recognizer on a main script with the fork’s
`-X weave=explain` option. The example uses ordinary Python and no Weave imports.

[Recognition v1](RECOGNITION.md) normalizes renamed bindings, aliases, temporary
values and explicit inner loops before estimating costs.

**Automatic dispatch** is now the default inside this opt-in compiler.
See [the cost model and new results](DISPATCH.md). The original experiment
is preserved at tag `weave-support-v1`. Its results below refer to forced reduction.

This opt-in Python prototype translates a small class of exhaustive permutation
averages into exact local averages. It sits alongside Weave Core. The standalone API does not
change CPython, install hooks or require native code.

From this directory, using Python 3.12 or later, run

    python3 freeze.py | cmp - frozen.json
    sha256sum -c compiler.sha256
    python3 verify.py --all
    python3 verify_dispatch.py
    python3 check_recognition.py
    python3 independent.py
    python3 bench.py

The forced benchmark overwrites pairs.csv. The recorded timing.txt columns after
the workload and n are source, transformed and compilation times in microseconds,
then paired warm speedup, paired speedup with the separate compilation time
added, and min/max warm speedup. Each summary is the median of seven measurements
except the ranges. Ratios are computed within each pair. The final rows for
n >= 16 measure only transformed execution.

    import inspect
    import workloads
    from compiler import compile_source

    compiled = compile_source(inspect.getsource(workloads.variance))
    print(compiled(workloads.matrix(16, 111)))
    print(compiled.trace)

Use only trusted source. The compiler executes it. The input contract is a
single standalone function of one matrix, standard builtins and the imports shown in
workloads.py. The frontend recognizes n = len(a), zero accumulators, one
permutations(range(n)) loop with straight-line integer expressions, and
Fraction(accumulator, factorial(n)) terms in the return expression. The names a, n and p here denote binding roles.
A single final integer division by factorial(n) is also accepted. At execution it requires a stable nonempty
square list/tuple matrix of exact ints. Symbolic tracing builds a fresh plan
for the supplied size. A rejected loop or input runs the original source.
Avoid huge n on a fallback path. Arbitrary source, mutation during execution,
effects, generators stored for later reuse, resource failures, dynamic bindings
and preservation of tracing events are outside the experiment. No general
Python equivalence guarantee is implied.

## Derivation

A fixed term can see only the positions of p used to index its operands.
For k distinct positions, each ordered injection into n images has (n-k)!
extensions. The mean therefore sums over n falling k possibilities, dividing
by that same number. Repeated positions share an image. Addition commutes
with averaging. Rename the positions within each summand by first occurrence
and reuse its expectation when the resulting expression matches. This is
valid after taking expectations, and generally unsafe inside products.
The local evaluator admits at most three positions per term.

For two linear sums X and Y, tracing constructs tables x[i,j] and y[i,j]
by collecting terms that observe p[i] = j, with absent rows treated as zero.
For simplicity omit the constant terms. Let D be their cellwise dot product,
R the dot product of row sums, C the dot product of column sums, and T the
product of grand totals. Equal domain positions force equal images, giving
D/n. Distinct positions require distinct images. Inclusion-exclusion removes
same-row and same-column pairs, restoring their intersection once.

    E[XY] = D/n + (T - R - C + D)/(n(n-1))

For n=1 the distinct contribution is empty. This general product rule was
supplied to the compiler. It selects the contraction by tracing operands,
without recognizing variance by name or supplying a variance identity.
The original return expression still combines the moments. The independent
test alone uses double centering. The mean and variance plans take quadratic
arithmetic work on the frozen assignment examples, ignoring integer bit cost.
The product plan stores quadratic tables. This prototype uses no full
symmetric-group character calculations.

## Evidence and limits

The fixture commit 8eb7fbf4b2f76ccc2520e6a684335c0a61021914 preceded compiler
implementation. Five development functions, four reserved functions and one
negative control were written together. The reserved sources were known during
design. Their optimized results were first tested after recording the compiler digest at that tag. The branch digest covers the current compiler and cost model.
They are synthetic transfer checks, not blind external application tests.
The portfolio example computes a cross moment and treatment computes the
second moment of a selected sum. The asymmetric control uses an unsupported
branch. No replacement of sampled random programs is attempted.

All 250 frozen results at n=3 through 7 agreed. Tests also exercise fallback,
repeated positions, large integers and an independent 96 comparisons through
n=128. Timings compare exhaustive and transformed Python on the same CPython
3.12.16 x86-64 process, alternating order, using seed 111. They include runtime
guards and symbolic planning. Parsing and translation are separately timed.
The compile-inclusive estimate excludes interpreter startup, source extraction
and imports. Seven pairs describe local variation, not a confidence interval.
At n=4 all nine transformed workloads lose. At n=6 the triangle motif loses
and the polynomial is near parity. At n=8 all nine win, including the
compilation estimate. The negative control still incurs wrapper overhead.
The follow-up dispatcher addresses this crossover.
