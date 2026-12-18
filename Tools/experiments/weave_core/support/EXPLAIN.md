# Explaining a permutation average

From the root of a built checkout run

```sh
./python -X weave=explain Tools/experiments/weave_core/support/accountant.py
```

The script prints `Average assignment cost: $863.00` on stdout. Here is the
diagnostic on stderr with the directory omitted.

```text
[weave] accountant.py:6 expected_cost  uniform permutation average | estimated width 1 | try reduction at n >= 5
[weave] accountant.py:6 expected_cost  reduced | n=8 | each single position has 8 equally likely images | skipped enumeration of 40,320 permutations
```

Each employee receives each job in exactly 7! of the 8! assignments.
The average total therefore equals the sum of the eight row averages.
The compiler derives the dependency on one position from the expression.
It accumulates exact contributions and converts the final quotient for Python
division. The script needs no imports from Weave.

## Scope

This experimental option **executes** the selected plan. Use trusted source.
The interpreter hands the already parsed main file to the recognizer before
bytecode compilation. It only considers top-level synchronous functions that
mention the name `permutations`. Imports, `-m`, `-c` and interactive input
are outside this experiment. Ordinary invocations skip the hook.

A candidate receives a static decision even if never called. For accepted
functions, a guard inside the function checks standard bindings on each call.
Small matrices run the original loop. Reduction requires a nonempty square
matrix of exact lists or tuples with exact integer entries. Unsupported inputs
and declined plans retain the original body. See [recognition](RECOGNITION.md)
for the restricted grammar. Explain mode loads extra modules, adds private
helper names to globals and a temporary local, and changes tracing events.
It assumes stable inputs and standard interpreter facilities during execution.

## Initial measurements at bfc78e1

From this directory run `../../../../python check_explain.py` and
`../../../../python bench_explain.py`. The latter rewrites [explain.csv](explain.csv).
The benchmark varies only the two matrix dimensions in the example. It checks
stdout equality and the reported strategy. Each row below gives median wall
time in ms with the observed range across nine pairs after one warmup pair.
Order alternates. These local development-build measurements include process
launch, imports, analysis, diagnostics into a pipe and exit.

| Employees | Plain | Explain | Decision |
|---:|---:|---:|---|
| 4 | 13.99 (12.29–18.53) | 45.48 (41.95–54.68) | Original loop |
| 8 | 65.47 (41.41–72.02) | 56.12 (44.88–73.37) | Reduced |
| 9 | 391.16 (285.19–465.54) | 63.73 (46.70–70.30) | Reduced |

The crossover models execution inside an existing process. Startup dominates
at four employees. Explain won five of nine pairs at eight and all nine at nine.

## Startup profile and integer assignment reduction

A surprisingly expensive step was turning the AST into text to compare
positions. On this development build, eleven separate runs of
`../../../../python -X importtime -X weave=explain accountant.py` gave
median cumulative import times of 10.07 ms for `_colorize`, 7.64 ms for
`fractions` and 1.01 ms for `_ast_unparse` with the previous compiler.
Import times can nest. The current example avoids all three. Other plans
still load the symbolic runtime on demand.

[Raw measurements](startup.csv) include 15 randomized rounds per size
after one warmup round with warm filesystem caches. Each process used
the same interpreter and a separate package directory on PYTHONPATH.
The application print was replaced by a result assertion. Explain mode
still wrote diagnostics into a pipe. Size zero denotes a separate control
that defines the function and builds an empty matrix without calling it.

| Variant | No call, median ms | Eight employees, median ms |
|---|---:|---:|
| plain, flag omitted | 14.21 | 44.47 |
| base, bfc78e1 | 41.69 | 42.38 |
| key, structural keys instead of ast.dump | 29.69 | 30.01 |
| struct, also eliminate ast.unparse | 26.26 | 28.96 |
| fast, also defer symbolic execution and specialize the average | 17.26 | 17.61 |

The last step recognizes a full sum of entries selected by a permutation.
Every matrix entry occurs exactly (n−1)! times. Cancelling that common
factor against n! before computation leaves a single integer sum divided
by n. This requires exact integer inputs and a final division. Explicit
Fraction results still use the general engine.

### Timing without reporting

Run `../../../../python bench_quiet.py` here. The harness removes diagnostic
construction from a disposable package copy. This is a benchmark control,
not a new interpreter option. Startup includes script loading, validation
and exit. Warm timings include the original function call and runtime guards.
The timer excludes the reporting of durations. Each process median uses
15 alternating pairs and each call median uses five batches in each of
three processes. The nine-employee plain loop uses one call per batch
while its reduced version uses 500.

| Employees | Plain process | Quiet process | Plain call | Quiet call |
|---:|---:|---:|---:|---:|
| 4 | 11.43 ms | 16.74 ms | 13.66 µs | 13.40 µs |
| 8 | 39.48 ms | 16.23 ms | 27.43 ms | 5.77 µs |
| 9 | 291.38 ms | 20.03 ms | 265.32 ms | 6.66 µs |

These measurements compare the original loop and a specialized algorithm
on the same interpreter. Import profiles and quiet timings came from
separate runs. Subtracting their medians cannot isolate I/O cost.
