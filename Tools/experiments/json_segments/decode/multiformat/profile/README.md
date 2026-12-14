# XML profile — where the event target spends time

This directory profiles the original multiformat implementation at
f1f19fe5a0. The experiment leaves that implementation and the shared row
program unchanged. [make_variants.py](make_variants.py) builds diagnostic
controls and one candidate, fast, locally from the same formats.c.

## Findings

For 256 rows with 40 child elements the original target received 10,497
start events, 10,497 end events and 10,240 text events, for 256 row sums.
The arithmetic is a small part of the work. Removing the row calculation
alone gave 0.99× original speed (CPU extrema 0.92–1.09×). Removing all
three callbacks gave 1.76× (1.73–2.07×), still including XML parsing
and some conversions. Diagnostic variants omit work and cannot produce
the requested result. Their ratios are not additive.

The [native samples](samples.csv) for the wide child target put 563 of
998 interrupted instruction pointers in the interpreter, 292 in pyexpat,
68 in _elementtree and 18 in _weave_formats. Two argument processing
symbols (vgetargs1_impl and convertitem.constprop.0) accounted for 58.
The wide attribute case had only 2 of 997 in _weave_formats and 379 in
pyexpat. These are approximate flat samples. Runtime calls made by the
target appear under their callees. No call stacks were collected.

In Modules/_elementtree.c, expat_start_handler builds a dictionary even
for an empty attribute list when calling a custom start method. The
original method takes METH_VARARGS and parses its two arguments with
PyArg_ParseTuple. The fast variant accepts METH_FASTCALL, checks arity
and types directly and borrows the two arguments. Everything else stays
the same. Measured allocator request counts stayed unchanged.

Another cost remains in expat_end_handler. The exact TreeBuilder bypasses
end-tag conversion. A custom end method requires makeuniversal, which
constructs a temporary bytes lookup key even when the name is cached.
Enabling only the no-op end handler raised requests from 20,592 to 31,086
on the wide child input. The target needs nesting depth but never reads
the closing name. A depth-only close operation is a candidate for future
profiling. For attributes, all names and values are converted before the
target can select its two fields.

## Complete result comparisons

| Layout | Original Weave vs tree, first / repeat | Fast vs original Weave, first / repeat | Fast vs tree, repeat |
| --- | ---: | ---: | ---: |
| 256 × 40 children | 0.95 / 1.02 | 1.20 / 1.20 | 1.18 |
| 256 × 40 attributes | 1.16 / 1.04 | 1.01 / 0.99 | 1.16 |
| 2,048 × 2 children | 1.19 / 1.17 | 1.14 / 1.27 | 1.42 |
| 2,048 × 2 attributes | 1.29 / 1.30 | 1.22 / 1.22 | 1.46 |

On 40 children, both original comparisons cross parity (0.91–1.17 and
0.99–1.06). The candidate beat the original on all five CPU medians in
both runs (1.11–1.32 and 1.16–1.24). On 40 attributes the effect is
unresolved. Attributes have only one start callback per row plus the root.

## Methods

Build the [parent](../README.md) first. Run sh run.sh here with W set to
the same GIL interpreter. This requires Linux x86-64, CPUs 1–5, GCC, nm,
taskset and symbol-bearing binaries. The sampler runs alone in a dedicated
single-threaded Python process for four CPU seconds per path. ITIMER_PROF
requested 1 ms ticks but delivered roughly 250 samples per CPU second.
The signal handler records RIP only. Postprocessing uses executable
mappings and nearest preceding text symbols, so stripped libraries, PLT
entries and inlining limit attribution.

[Stage sweep](summary.csv) and [repeat](repeat.csv) use the parent
synthetic inputs, a complete tree with Python arithmetic as reference,
and the original and candidate native targets with identical program
bytes. All three full paths are checked for matching results. Controls
return zero. Empty has no event methods, start/end/data only their named
no-op method, events all three no-ops, unpack additionally parses the
start arguments, and no_math leaves selection and numeric conversion
enabled. Each target is created per parse. The harness calls ElementTree
directly, excluding compilation, frontend guards and Python fallback.

[First rounds](stages.csv) and [confirmation rounds](confirm.csv) use
12 and 24 randomized paired rounds per CPU, two documents per timing,
one pinned process, and process CPU time. Ratios are medians of per-CPU
median reference/candidate times. Low and high are CPU extrema, not
confidence intervals. Absolute times are aggregated separately. Calls
and bytes are Python MEM/OBJ requests in a separate warmed call.

The fast target passed the 7,056-case multiformat checks and frontend
tests, also with extension ASan and UBSan (leak detection disabled).
Additional tests cover invalid start arguments. The standard ElementTree
suites ran 544 tests with 13 skips.
