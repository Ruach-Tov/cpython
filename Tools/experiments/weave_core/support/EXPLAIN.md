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

## Quiet execution

Use `./python -X weave=on Tools/experiments/weave_core/support/accountant.py`
to run the same guarded computation without diagnostics. Both modes are
opt-in. The quiet path checks CPython's native syntax tree before importing
Weave or making Python AST objects. A candidate must contain the final
loop and return required by the recognizer. The iterator must call
`permutations` or have a possible local alias. The Python recognizer still
checks eligibility. Keep this necessary condition in sync with any grammar
expansion and run the isolated positive and negative tests in
`check_explain.py`. Explain mode inspects more functions to report rejections.

The cost model uses a slotted record. Its tree traversals use a local stack
because both namedtuple and ast.walk used to require collections. Traversal
order is immaterial for these membership checks and counts.

## Lazy specialization in quiet mode

The native compiler inserts a guarded call in each plausible function.
The original Python body remains in place. The helper owns a private
snapshot and counts demand without calling user-defined length methods.
Exact lists and tuples below size five bypass the optimizer. Sizes five
and six contribute 120 and 720 permutations toward a 5,040 threshold
per definition. The 42nd five-row call or seventh six-row call triggers
recognition. Size seven and above trigger it immediately. This heuristic
estimates work and cannot guarantee profitability.

The first caller to remove the snapshot compiles it. Reentrant or competing
calls can execute the original loop while the plan is unavailable. A successful
plan is reused with binding and input checks. A rejection releases the snapshot
and leaves the original loop active. Counts are approximate under contention.
There is no cross-process cache. The helper and its private state are visible
through introspection. This experiment assumes trusted code, standard library
bindings and stable inputs.

The tokenizer retains decoded UTF-8 up to a 64 KiB threshold. Before running
the script, the interpreter copies just the lines of candidate functions and
frees the file buffer. The compiler parses each saved definition on demand.
It never reopens the script. On reaching the limit, normal streaming resumes
at the next safe boundary and each candidate instead gets a Python AST snapshot.
This bounds extra source retention, not the size of a multiline token or AST.
Large files containing candidates can still pay for initializing AST types.

## Scope

This experimental option **executes** the selected plan. Use trusted source.
In explain mode the interpreter hands the parsed main file to the recognizer before
bytecode compilation. It only considers top-level synchronous functions that
mention the name `permutations`. Imports, `-m`, `-c` and interactive input
are outside this experiment. Ordinary invocations skip the hook.

Explain mode reports a static decision even if never called. For accepted
functions, a guard inside the function checks standard bindings on each call.
Small matrices run the original loop. Reduction requires a nonempty square
matrix of exact lists or tuples with exact integer entries. Unsupported inputs
and declined plans retain the original body. See [recognition](RECOGNITION.md)
for the restricted grammar. Both modes can load extra modules, add private
helper names to globals and a temporary local, and change tracing events.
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

Run `../../../../python bench_quiet.py` here. The current harness uses
`-X weave=on`. The historical measurements below used a disposable
package copy with reporting removed before the option was introduced. Startup includes script loading, validation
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

## Native candidate check at 7719221

Run `../../../../python bench_gate.py` from this directory to replace
[gate.csv](gate.csv). [gate_first.csv](gate_first.csv) retains a noisier
first run. Both runs use the same development interpreter with the flag
omitted or enabled. Each workload has a warmup pair followed by 61 pairs
in randomized order. No application output or import profiling is included.
Times include process creation and exit. The final columns give the median
paired difference (on minus plain) and its distribution-free sign interval
(order statistics 23 and 39, nominal 96% coverage for independent continuous
pairs). System load can correlate samples. Differences need not equal the
difference between marginal medians.

| Second run | Plain ms | On ms | Difference ms | Interval ms |
|---|---:|---:|---:|---:|
| Empty | 16.914 | 16.687 | −0.193 | −1.354 to 0.852 |
| Unrelated function | 14.415 | 14.626 | −0.004 | −0.332 to 0.498 |
| 1,000 unrelated functions | 42.682 | 46.235 | 3.199 | −0.227 to 5.575 |
| Ordinary accumulation loop | 18.274 | 19.307 | −0.016 | −0.785 to 0.765 |
| Eligible definition only | 16.087 | 21.191 | 4.936 | 3.881 to 6.239 |
| Four employees | 15.488 | 18.811 | 3.716 | 2.287 to 5.593 |
| Eight employees | 56.190 | 21.343 | −29.760 | −38.092 to −25.812 |

In both runs, the first four intervals included zero. This does not establish
equivalence. A candidate still pays import and compilation costs even when
never called or when its input is too small for reduction. These results
cover the experimental main-script permutation recognizer only.

## Lazy startup measurements

Build this checkout and 7719221 with matching configurations. From this
directory run the following, substituting paths to the earlier build.

```sh
../../../../python bench_lazy.py /path/to/previous/python /path/to/previous/Lib
../../../../python bench_snapshot.py
```

[Raw timings](lazy.csv) cover 31 randomized triples after a warmup triple.
Plain and lazy use the current executable. Eager uses the saved earlier
executable and package. All workloads assert results where applicable and
produce no output. Times include process creation and exit. The last column
gives the central order-statistic interval (10th and 22nd of 31) for the
paired difference in ms, lazy minus plain. Shared host noise limits precision.

| Case | Plain ms | Eager ms | Lazy ms | Paired interval ms |
|---|---:|---:|---:|---:|
| Unrelated | 11.716 | 11.964 | 11.758 | −0.714 to 0.596 |
| Definition only | 12.443 | 15.825 | 12.501 | −0.357 to 0.666 |
| Four employees | 12.660 | 16.684 | 12.826 | −0.501 to 0.536 |
| Five | 12.471 | 15.938 | 12.656 | −0.652 to 0.535 |
| Six | 13.035 | 16.154 | 13.037 | −0.842 to 1.665 |
| Seven | 16.611 | 15.790 | 16.080 | −1.506 to 1.960 |
| Eight | 44.143 | 17.569 | 17.251 | −28.430 to −26.103 |

Only the eight-row case clearly separated from plain in these process runs.
The same-process guard can still cost time on small repeated calls.

Five isolated tracemalloc runs per mode showed roughly 910 additional live
bytes for the ordinary unused definition. With 8 MiB of preceding comments,
peak traced allocations were about 0.60 MB plain and 0.93 MB lazy, down
from 17.28 MB in an intermediate unbounded snapshot prototype. These are
Python allocator measurements, not process RSS.
