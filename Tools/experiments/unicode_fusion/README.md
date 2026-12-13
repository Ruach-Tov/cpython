# Private Unicode assembly on stock CPython

> The Analytical Engine weaves algebraical patterns just as the Jacquard loom weaves flowers and leaves.
>
> — Ada Lovelace, [Note A to *Sketch of the Analytical Engine*](https://www.fourmilab.ch/babbage/sketch.html) (1843)

See [Weave compiler experiment](bytecode/README.md) for compile-time f-string plans, lifetime checks and paired CPython 3.16 runs.

See [the Weave ensemble](ENSEMBLE.md) for pre-bytecode baselines, holdouts and string-lifetime measurements.

See [line and screen probes](SCREENS.md) for six repeatable text rendering workloads.

See [reusable Weave plans](WEAVE.md) for compile-once templates, guarded binding and the measured reuse threshold.

See [Weave formatting instructions](FORMATTING.md) for shared field lowering, tests and Cave prompt timings.

See [Colossal Cave prompt replay](CAVE.md) for a deterministic interactive text workload.

See [variable-width SIMD packing](VARIABLE.md) for bounded scratch, exceptional tiles and comparisons with unicode-fusion-v2.

See [SIMD across field boundaries](LANES.md) for grouped classification and replay of 16- and 32-byte slices.

See [single-pass tile sizing](TILE.md) for the removal of span descriptors and key remapping.

See [dirty 16-byte field profiling](DIRTY16.md) for sizing costs, escape position and a within-field emission probe.

See [retained dirty masks](BATCH.md) for the short-field SIMD batch kernels, masked tails and compact records.

See [short-field profiling](SHORT.md) for the 64-byte regression, scalar cutoff and isolated sizing and replay probes.

See [active classifiers and clean groups](CLASSIFIER.md) for the implementation, LLVM comparison and paired sweeps.

See [plain ASCII profile](ASCII_PROFILE.md) for the regression analysis and isolated probes.

See [nested JSON and HTML transformations](TRANSFORMS.md) for composing operations over whole programs.

See [native producer appends](NATIVE.md) for the descriptor-free C interface and small-document results.

See [composing producer plans](COMMON.md) for the shared JSON, HTML and Unicode builder.
See [native assembly and destination selection](STRATEGIES.md) for the follow-up measurements.

These opt-in experiments run on an unmodified interpreter. Neither the Unicode object layout nor the extension call path changes. Only participating producers defer work. A private operation can pass pieces into another private operation. Ordinary Python results, repr hooks, and extension consumers still receive actual strings. Unrelated extensions can walk frames without encountering a new str representation. The experiments do not turn arbitrary Python join calls into lazy operations.

## Four ways to avoid temporary text

* fusion.py sends recursive pprint components to one StringIO writer or one list followed by join. The outer pprint layout algorithm remains unchanged. The guarded variant returns fixed strings for empty built-ins and dispatches singleton dictionaries to the original method. Printer overrides and custom representations retain stock paths. This is a process-local benchmark substitution for a private method, unsuitable for concurrent installation. The change also removes some Python calls and per-level lists, so timings include those effects.
* template.py defers Docutils visitor-field joins until a template requests them and caches repeated references. This is an isolated replay over 49 HTML5 documents from pyperformance, with parsing, file I/O and visitor execution excluded. Every result and a repeated-field template matched stock. Only the default writer and template contract were exercised.
* extra.py streams an HTML table directly into StringIO. It compares with formatting one string per row, joining and wrapping. Both use html.escape.
* slices.py and spans.c implement an immutable plan of exact strings and source ranges with one final Unicode allocation for nonempty output. A partial slice shorter than 64 characters or at most one eighth of its source is copied immediately. These are exploratory retention thresholds. They are independent of the CPU crossover. Whole strings pass through. A partial wide string can require scanning to find a narrower output kind.

## Compatibility and correctness

On stock Linux x86-64 CPython 3.12.16, the same two extension binaries read output before and after installing the pprint variants. One reads PyUnicode_KIND, DATA and GET_LENGTH. The other uses the 3.10 Limited API and UTF-8 with explicit lengths. The optional span producer uses the full CPython API and must be built for the interpreter. No other extension needs to be rebuilt. These are same-interpreter checks, not a cross-version binary certification.

Each pprint mode passed 515 differential cases and the 3.12.10 test_pprint suite (44 tests with one expected failure). Checks include recursive inputs, printer overrides, custom repr returning a str subclass, compact layouts, depth, Unicode and embedded NULs. The span tests checked 5,000 randomized plans, including lone surrogates on the direct reader path, and six malformed inputs. In a separate retention probe the ten-character slice left 51 traced bytes live versus 1,048,617 with an unconditional borrowed range. This measures live allocation after dropping the source.

Python-level fusion changes call stacks, callback visibility and temporary object lifetimes. Deep recursion limits, mutation from arbitrary callbacks and all subclass behaviors have not been exhaustively verified. Public Python methods used by these experiments keep returning eager strings. A transparent deferred str accessible through existing direct-data macros would require a different compatibility analysis.

## Reproduction

Use a disposable environment. Run from this directory with stock 3.12 and its development headers. Point LIB at the 3.12.10 Lib directory and SUITE at the pyperformance checkout from ../unicode_shadow. Install docutils 0.22.4 for template replay.

    bash build.sh
    python3 verify.py "$LIB"
    python3 check_spans.py
    export PYTHONHASHSEED=1
    python3 bench.py > results.csv
    python3 extra.py > extra.csv
    python3 repeat.py > repeat.csv
    python3 template.py "$SUITE/pyperformance/data-files/benchmarks/bm_docutils/data/docs" > replay.csv
    python3 report.py results.csv extra.csv repeat.csv replay.csv

The recorded runs used CPU 3 on a shared AMD EPYC 9V74 host (CORE=3 for benchmark scripts, taskset -c 3 for replay). Inputs are prepared before measurement. The two large pprint inputs use the pyperformance recipe. This is a custom paired harness, without pyperf worker calibration. Each ratio is stock time divided by variant time within the same round. Reported ranges are observed minima and maxima, not confidence intervals. Peaks come from one separate tracemalloc pass per case and mode, exclude prebuilt inputs, and do not measure RSS or cumulative allocation traffic.

results.csv contains five randomized wall-time rounds of stock, join and writer. Disregard its first safe_repr timing block because exploratory processes overlapped it. extra.csv repeats that block in isolation for seven rounds using the original traced peaks and adds nine rounds of HTML and span controls. repeat.csv measures guarded dispatch in seven paired rounds with process CPU time in ns and elapsed time in wall_ns. Its two large cases have empty peak fields (displayed as zero by report.py). replay.csv has twelve alternating wall-time rounds. The report prints case, variant, pairs, stock and variant median milliseconds, paired median speedup, minimum, maximum and both peaks in bytes.

## Observations

| Workload | Median speedup | Observed range | Traced peak stock → variant, bytes |
|---|---:|---:|---:|
| guarded safe_repr | 1.38× | 1.01–1.93 | see writer below |
| guarded pformat | 1.50× | 1.14–2.30 | see writer below |
| guarded distinct record repr | 1.29× | 0.86–1.50 | 554940 → 319400 |
| guarded distinct pformat | 1.18× | 0.99–3.98 | 274088 → 158797 |
| guarded long fields | 1.17× | 0.60–1.79 | 3438479 → 2364481 |
| guarded late emoji | 1.09× | 0.71–1.27 | 10414945 → 9288868 |
| guarded flat integers | 1.54× | 1.26–1.66 | 667039 → 133288 |
| guarded singleton dict | 0.75× | 0.55–0.89 | 990 → 990 |
| guarded empty dict | 1.84× | 0.99–2.47 | 64 → 64 |
| Docutils HTML template only | 2.45× | 1.15–3.30 | 3443469 → 1902095 |
| HTML table writer | 0.85× | 0.77–1.21 | 202300 → 114634 |
| spans, 80 character prefix | 0.27× | 0.18–0.68 | 215885 → 155027 |
| spans, 1024 | 0.44× | 0.36–1.77 | 2103885 → 1131027 |
| spans, 16384 | 1.36× | 1.05–3.09 | 32823885 → 16491027 |

The unguarded writer reduced safe_repr peak from 18,352,078 to 9,451,138 bytes and pformat from 18,352,366 to 9,675,847. Collecting pieces instead raised those peaks to 64,378,945 and 64,379,233. The sink strategy matters even if both avoid the same nested joins.

Prefer explicit fusion for large producers. The singleton fallback still pays wrapper dispatch on recursive calls. A future in-place method change should preserve the original small path without wrapping it. The span tests include Python plan construction for 1,000 fields with decimal suffixes. At small sizes tuple construction dominates. Further experiments should move plan construction into the producer and sweep lengths before selecting a speed threshold.
