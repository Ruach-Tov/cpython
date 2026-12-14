# Scalar roots in the built-in JSON trial

Follow-up to [the unchanged application ensemble](../README.md) at c7c88be.
This remains a separate Linux x86-64 GIL 3.16 build. The normal interpreter
build is unchanged.

## Why the fallback was avoidable

JSON Patch compares serialized values while constructing a diff. One call
to make_patch followed by to_string made 89 dumps calls. Strings already
bypassed iterencode. Of the 67 remaining calls, 66 encoded individual
numbers or booleans. Previously all 66 declined the planner, constructed
fresh state, and went through the general writer.

[Scalar emission](scalar.h) handles exact integers, floats, booleans and
None with no children to visit. Integer magnitudes through 64 bits use
the existing digit-pair emitter. Larger integers retain CPython's decimal
digit limit. Finite floats use the existing binary64 formatter, including
negative zero. Nonfinite floats share the encoder's allow_nan policy.
Subclasses and indented calls stay on their existing paths. A successful
call returns the usual one-element tuple of text chunks.

[Instrumented built-in](counts.csv) results for the same JSON Patch input
show 67 guard passes, 66 scalar emissions, zero fallback dictionaries,
zero fallback method bindings and zero encoder constructions. These are
specific counters and do not imply zero overall allocations.

## Results

[Combined](results.csv) • [Incremental ratios and output hashes](increment.csv)
• [Paired CPU times in ns](pairs.csv)

| Case | vs previous built-in | vs stock 3.16 |
| --- | ---: | ---: |
| JSON Patch | 1.148x | 1.291x |
| 123456 | 1.383x | 1.840x |
| 0.625 | 1.725x | 2.276x |
| True | 1.493x | 2.158x |
| None | 1.459x | 2.035x |
| 10 ** 100 | 1.289x | 1.610x |
| Empty dict | 1.008x | 2.135x |
| Simple dict | 0.986x | 2.028x |
| Starlette | 0.994x | 2.498x |
| AnyTree | 1.002x | 1.422x |

The initial scalar-only JSON Patch trial gave 1.192x over the previous
build. The table reports fresh measurements after restoring the two
public string helpers' Argument Clinic wrappers. The final per-CPU median
JSON Patch ratios ranged from 1.095 to 1.155 against the previous built-in.
The small change on simple dicts crossed parity (0.939–1.058).

[Starlette profiling](star.txt) sampled complete JSONResponse construction
on CPU 7 using SIGPROF. Of 1,239 candidate samples, 188 landed in
np_emit_leaf, 177 in np_emit, 129 in _PyDict_Next, 98 in np_visit,
86 in np_leaf and 76 in unicode_encode_utf8. Symbol attribution is
approximate, especially with inlining. Starlette uses custom options.
The previous and current builds each still construct one encoder per
response. A useful next test is whether a plan can retain safe traversal
information for repeated record layouts, while guarding against mutation.
The samples alone cannot establish the gain.

## Previously sealed applications

The candidate and fixtures were [frozen](freeze) before first execution.
Both sweeps matched stock output, and the freeze hashes were rechecked.
These tasks are now known regression workloads.

| Case | vs previous built-in | vs stock | CPU range vs stock |
| --- | ---: | ---: | ---: |
| Mistune | 0.997x | 0.977x | 0.959–1.010 |
| PrettyTable | 1.021x | 1.034x | 0.942–1.109 |
| jsonpickle | 1.012x | 1.105x | 1.043–1.184 |

The three-case geometric mean was 1.037x stock and 1.007x previous.
Only jsonpickle entered the JSON planner, once for a list. None used
the scalar-root path. No new application tuning followed these results.

## Validation and reproduction

Each case used two sweeps across six pinned logical CPUs with four
resident processes in rotated randomized order. Each sweep used 12 rounds
for the focused group and 16 for the sealed group. Timings are warm
process CPU time per operation. Ratios divide reference by candidate,
taking the median of paired ratios within each CPU and then the median
across CPUs. Ranges describe this shared host, not confidence intervals.
The harness checks the repr digest of the last result of each batch.
Application code is unchanged. Stock is 061e71b, woven is Pipeline with
its ordinary encoder, previous is c7c88be, and auto is this trial.

From a disposable copy of this directory, set TREE, STOCK and LAZY as
in the parent and FIELD to the absolute prepared fieldtest directory
with deps/ and auto/. Run bash reproduce.sh. The script uses the parent's
stage.py, cases.py and smoke.py, and the lazy experiment's sample.so.
The archive and SIMD prerequisites are the same as the parent.

The [differential check](verify.py) compared 201,343 outputs or exceptions
with stock, including 100,000 random double bit patterns, 100,000 random
integers, boundaries, subclasses, nonfinite policy and digit limits.
The [API checks](api.py) exercised signatures, error messages, callbacks,
descriptor invalidation, collection and threads. Both checks matched
under UBSan on the combined encoder translation unit with Python dev mode.
The JSON, CSV and tomllib tests ran 434 tests, five skipped, no failures.
Isolated startup and three fresh subinterpreters passed. This is a focused
check and does not establish full compatibility or measured energy savings.
