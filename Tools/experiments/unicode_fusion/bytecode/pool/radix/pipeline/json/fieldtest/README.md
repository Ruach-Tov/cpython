# Unchanged applications and a built-in JSON trial

Based on ba71e0a, this experiment links Weave's encoder into a disposable
Linux x86-64 GIL 3.16 executable and activates it from the standard
library. There is no application source edit, startup hook, adapter import
or site configuration in the automatic arm. The branch's normal build
is unchanged. This is a feasibility test for the Python executable.
Embedding, installation, other platforms and free-threading are untested.

## Unseen workloads

[Selection](split.txt) preceded benchmarking. These were new tasks for this
experiment. They exercise real package functions on deterministic local
inputs. Timings cover warm in-memory work, excluding imports, file I/O,
network service and shell startup. Sixteen of 17 attempted tasks ran.
The original eighth holdout svgwrite 1.4.3 replaces a private ElementTree
serializer and fails on a five-argument call even on stock 3.16. It is
listed separately and excluded from ratios. The jc fixture was corrected
to use aligned df columns after stock rejected the initial sample.
The implementation was not tuned on these applications. The evaluated
holdout is now known. Keep Mistune, PrettyTable and jsonpickle sealed for
a later evaluation. No workload from these three was run.

## Results

[Combined](combined.csv) • [first](final-summary.csv) • [second](repeat-summary.csv)
• [coverage](coverage.csv) • [input types](inputs.csv)

Four resident processes ran in serial on each of six pinned logical CPUs,
16 rounds per CPU per sweep with randomized blocks of four rotated
orders. Two sweeps yielded 192 paired process CPU observations per task.
Each measured batch compares the repr SHA-256 of its last output with
the warmed stock result. All matched. This is a check on the fixtures,
not proof of semantic equivalence.

* stock uses the original GIL 3.16 build at 061e71b.
* woven uses the Pipeline bytecode interpreter and its ordinary encoder.
* opt uses woven with the ba71e0a encoder adapter loaded before the apps.
* auto uses a separate executable with built-in _json and the current
  stock scanner. It includes the prepared and deferred-state paths.

Ratios divide reference by candidate, so above one is faster. Take the
median paired ratio on each CPU, then the median across CPUs. Cohort rows
take equal-weight geometric means per CPU before that final median.
Absolute times are independent medians. Ratios need not multiply. Low
and high are CPU extrema, not confidence intervals. This is a noisy
shared guest. Some checks on other CPUs overlapped the sweeps.

| Cohort | Woven vs stock | Automatic vs opt-in | Automatic vs stock | CPU range vs stock |
| --- | ---: | ---: | ---: | ---: |
| Regression, 9 | 0.991 | 1.043 | 1.182 | 1.156–1.207 |
| Holdout, 7 | 1.012 | 1.004 | 1.056 | 1.029–1.085 |

The holdout ratios versus stock were 1.014 and 1.064 in the individual
sweeps. No clear additional holdout speedup comes from static linking.
Starlette's JSON response (2.46x), AnyTree export (1.51x), Python JSON
Logger (1.28x), JSON Patch (1.24x) and PyJWT (1.11x) improved on all
six CPUs in the pooled data. Benefits are concentrated in JSON users.
In particular, Starlette supplied custom options. Its result cannot be
credited to the default-state guard.

Coverage comes from separate untimed runs. The built-in trace counts
dumps and iterencode calls, returns through the guarded path and executed
package BUILD_WEAVE and arithmetic/parse opcodes. The counter build
cross-checks guard passes and records fallbacks and fresh constructors.
A guard pass can still require general encoding. JSON Patch issued
89 dumps calls, including 22 strings handled before iterencode.
Of 67 guarded entries, 66 fell back. The type census found 22 integers,
22 booleans and 22 floats plus one list. Scalar-root handling is a
promising next experiment. TOML writing executed 63 BUILD_WEAVE operations,
packaging executed one, and no arithmetic/parse operations were observed.
No path-specific conclusion follows from timing alone.

## Watch list and validation

The four lowest ratios were rechecked separately over 32 rounds per CPU.
[Results](watch.csv) were 0.986 for pycodestyle, 0.980 for Click, 0.975 for
Markdown and 0.970 for jc. Every range crossed parity. The original
0.898 pycodestyle ratio did not reproduce at that magnitude. None of
the four exercised the measured package-level Weave sites. Keep them
as controls for broad interpreter and layout effects.

An early link omitted interpreter API symbols required by _interpreters.
The final link retains the complete static archive. All reported timings
use that corrected executable. Isolated startup with -I -S, three fresh
subinterpreters, array_hook, cycles and nested serialization passed.
The combined test_json, test_logging, test_tomllib and test_csv run
reported 731 tests, 14 skips and five errors. The same five logging
errors occurred on stock, four denied socket operations and a missing
socket in a reconnection test. No JSON errors. This is not a clean
full-suite pass. No energy measurements were made.

## Reproduce

Use a disposable workspace outside TREE. Set absolute paths TREE to a
built 3.16 GIL Pipeline tree, STOCK to the stock executable and LAZY
to the [lazy experiment](../constructor/reuse/lazy/) working directory
after build.sh and count.sh, with ctor.so and v5/ objects retained.
Run bash reproduce.sh on Linux x86-64 with GCC and CPUs 1–6. Use the
prebuilt SIMD objects only on a compatible CPU. The script downloads
the pinned wheels, checks hashes and installs them only into deps/.
Run auto/python -I -m unittest test.test_json test.test_logging
test.test_tomllib test.test_csv from scratch, keeping test.log free.

The paired files omit repeated hashes and coverage fields. Recompute
the combined table with the following command.

```sh
python3 summary.py pairs-regfinal.csv pairs-regrepeat.csv pairs-holdfinal.csv pairs-holdrepeat.csv
```
