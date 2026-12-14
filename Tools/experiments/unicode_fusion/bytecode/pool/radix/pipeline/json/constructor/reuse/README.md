# Reuse the JSON encoder's planning configuration

This opt-in experiment follows the [3.16 constructor port](../README.md).
The Python adapter installs one bound method per configured json.encoder
module. Its owner holds the default separators, ASCII escape function,
indent and flags. Both markers and defaultfn on this template are None.
No document or user callback is cached.

The adapter reads the regular encoder options in order. The native method
checks identity, including exact Boolean singletons. On a match, it runs
only the speculative planner. All mutable plan data belongs to this call.
A declined plan continues directly into general encoding with a fresh
encoder, the original callback and this invocation's markers. Changed
options use the normal Clinic constructor and can still use the planner.
The Python adapter retains the original path for a replaced constructor
or streaming iterencode. An empty marker dictionary and a bound default
method are still created by Python on ordinary calls.

## Evidence

The [separate counter build](counts.csv) observed one template construction
at setup, then zero new native encoders during the 4,001 calls in a
pyperformance json_dumps mix. Both fallback controls constructed one per
call. This counts native encoder constructions only.

Two [paired](first.csv) [sweeps](second.csv) used the same Weave GIL 3.16
interpreter, pyperformance 1.14.0 inputs, and process CPU time per call.
Each CPU ran 16 rounds, rotating four arms in random blocks. Ratios are
medians over eight logical CPUs of within-CPU median reference/reuse
ratios. They include both constructor avoidance and the new call path.

| Case | vs previous ctor | vs same binary with reuse off | vs stock encoder |
| --- | ---: | ---: | ---: |
| EMPTY | 1.473 / 1.356 | 1.335 / 1.351 | 1.348 / 1.485 |
| SIMPLE | 1.202 / 1.280 | 1.231 / 1.157 | 1.675 / 1.397 |
| NESTED | 1.189 / 1.205 | 1.092 / 1.098 | 2.071 / 1.867 |
| HUGE | 1.016 / 1.037 | 0.977 / 1.072 | 2.343 / 2.230 |
| Sorted keys | 1.032 / 1.027 | 1.077 / 1.081 | 1.094 / 1.063 |
| Default callback | 1.055 / 1.024 | 1.060 / 1.019 | 1.041 / 1.111 |

The shared host was noisy. Same-binary EMPTY ratios ranged from 1.216 to
1.947 and 1.134 to 1.532. SIMPLE ranged from 1.117 to 1.434 and 0.957
to 1.683. The HUGE and fallback ranges crossed parity in both runs.
[Samples](profile.txt) give mode, field count, symbol, hits and total.
The interpreter loop and frame setup dominated the remaining EMPTY profile.
No energy measurements were taken.

## Reproduce

Work in a disposable copy of the parent constructor experiment after
building ctor.so. Copy the files in this directory into that working
directory alongside ctor.so and v5/ctor.c. Retain the parent's TREE,
MULTI, pyperf and official_dumps.py setup, including sample.so.
Use Linux x86-64 with CPUs 1 through 8. Run each command in a fresh
process. Installing and switching adapters is for isolated tests only.

```sh
export TREE PYTHONHASHSEED=1 PYTHONPATH="$MULTI/fixed/opt:$PYTHONPATH"
bash build.sh
"$TREE/python" check.py
bash count.sh
"$TREE/python" count.py
"$TREE/python" bench.py 203 >run1.csv
"$TREE/python" bench.py 881 >run2.csv
python3 stats.py run1.csv
python3 stats.py run2.csv
taskset -c 4 "$TREE/python" profile_dict.py
```

The checks compare outputs and errors with stock, including subclasses,
option mutation, recursive callbacks on the same encoder, cycles, callback
failure, collection and threaded calls on the GIL build. The JSON suite
ran 259 tests with one skip and no failures. Free-threaded builds remain
untested. The legacy split decoder stays disabled.
