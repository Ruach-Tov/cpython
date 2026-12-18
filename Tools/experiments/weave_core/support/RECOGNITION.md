# Weave Recognition v1

A programmer can accumulate a sum in a loop or use a generator. The same
position in a permutation may be called assignment[worker] in one function
and p[i] in another. Weave now recognizes these relationships before
choosing an execution strategy.

## Try it

Run from this directory with Python 3.12 or later.

    from check_recognition import EXAMPLE
    from compiler import compile_source
    from workloads import matrix

    g = compile_source(EXAMPLE)
    print(g.normalized, g.output_division)
    print(g(matrix(8, 17)), g.trace)

The example computes an average by summing costs over all assignments
and dividing by factorial(employees). The frontend identifies the matrix,
extent, permutation, bound indices and reduction variables by their definitions.
Local aliases can refer to known operations. It resolves a single-use inner
loop temporary and recognizes both operand orders for additive updates.
An explicit zero-initialized scratch sum followed by a range loop becomes
a generator sum. No variable bound only inside that loop can escape it.
A list comprehension consumed by sum can become a generator under the
same restricted input assumptions.

The normalized Python source is the interface to the preexisting translator.
An ordinary final integer division is recorded separately as output_division.
Weave first computes an exact rational mean and then divides its integer
numerator by its integer denominator once. This preserves the intended
single rounding in the example. No floating-point summation is reassociated.

## Scope

Only use trusted, standalone functions with standard bindings. compile_source
executes the supplied source. No import hook or interpreter patch is installed.
The prototype accepts a narrow grammar including a single positional argument,
a length binding, zero accumulators, one uniform permutation loop, straight-line
integer terms and selected inner range sums. Rebinding, filtered loops,
arbitrary calls and unsupported outputs are grounds for declining recognition.
The original source remains the fallback for ordinary one-argument functions.
The runtime checks exact integer entries and built-in square matrices before
taking a reduced path. See README.md for restrictions on effects and mutation.
A rejected calculation can still incur factorial work.

## Measurements

The fixture commit 2b4db5141e1802b065a22e3bf83620d52a1839ad freezes two
digests covering sources and reference behavior. The 108 positive cases
are twelve spellings of each of nine synthetic statistics. They normalize
to exactly nine forms. The previous compiler reduced 18. The revised one
reduced all 108 and declined 24 negative controls. These are correlated
source variants. The final three families were reserved from development
runs of the new recognizer but were visible during design and baseline testing.
There is no blind external validation.

The checker compares forced and automatic modes at four sizes with two seeds,
including result type, value or exception message, and final matrix contents.
All 2,112 comparisons passed on both CPython 3.12.16 and a local experimental
3.16.0a2+dev build. Additional probes check binary64 results and overflow,
a direct nested sum, and near misses. The previous support and dispatch tests
and 96 double-centering comparisons also passed on both builds.

The local CPython 3.12.16 benchmark uses seven positions, seed 2026, five
rotating timing rounds and medians per variant. The 90 newly reduced programs
had a median 33.02x speedup over their original functions for repeated calls
and 4.51x including compilation plus one execution. The latter compares
against an already available Python function. It excludes imports, interpreter
startup and source extraction. Median build time on those cases rose from
190 to 474 microseconds as they moved from rejection to full translation.
For the 18 previously reduced cases median build time went from 455 to
464 microseconds. The timings are illustrative and machine dependent.
No small-size one-shot performance claim follows from this test.

## Reproduce

    python3 check_recognition.py
    git show b33c75b5028ec64cdea5206a194a02038d9e8e43:Tools/experiments/weave_core/support/compiler.py > previous.py
    python3 bench_recognition.py previous.py > rerun.csv

The benchmark loads trusted previous code with runpy. The cost module is
unchanged between versions. The CSV contains median microseconds and paired
speedup ratios. The cold column measures compilation and execution together.
