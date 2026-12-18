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

## Fresh-process measurements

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
