# Defer marker allocation and default method binding

Follow-up to [configuration reuse](../README.md), opt-in on this GIL
CPython 3.16 tree only. No Python string or extension ABI change.
This prototype depends on private interpreter details.

## What makes the shortcut legal

The adapter installs an experimental one-shot path in JSONEncoder.iterencode.
During setup it materializes the default encoder's instance dictionary
once, verifies the first nine shared keys against their names and checks
the ordinary attribute lookup behavior of the class. That includes
checking that default is a Python function and the class separators
are the same exact strings retained by the template.

At each call the guard requires the same nonzero CPython type version,
constructor and ASCII escape function. It checks a live embedded split
dictionary with exactly six populated options, each in its expected
slot and holding the exact expected singleton. This leaves no populated
instance overrides. Inline keys can grow without moving existing slots.
A new mapping, a different type version, a subclass or a changed option
falls through to the previous code before planning. A changed class
disables the specialization until a fresh installation.

Only a matching call enters the planner directly. Its active traversal
path catches cycles and declines the plan. If the planner declines without
raising, the fallback binds the default method and allocates markers,
then enters the general encoder without retrying the plan. A matching
call can still need these objects. The [diagnostic counters](counts.csv)
show 100 of each for 100 unsupported inputs and zero of each for 4,001
successful official calls. Counters cover these specific sites only.

## Timings

Process CPU time per call, median of eight per-CPU median reference/lazy
ratios, [seed 109](a.csv) and [seed 357](b.csv). Each CPU ran 16 rounds
with four arms rotated in randomized blocks. Arms used separate fresh
json modules in the same Weave interpreter so switching benchmarks never
invalidated a type version. The reuse and lazy arms share the same native
binary. Stock refers to the ordinary 3.16 encoder on that interpreter.
These are selected pyperformance inputs, not a full suite run.

| Workload | vs reuse | vs stock encoder |
| --- | ---: | ---: |
| EMPTY | 1.450 / 1.368 | 2.227 / 2.039 |
| SIMPLE | 1.275 / 1.255 | 2.098 / 2.009 |
| NESTED | 1.174 / 1.141 | 2.275 / 2.116 |
| HUGE | 1.009 / 1.033 | 2.296 / 2.143 |
| Synthetic customer record | 1.225 / 1.230 | 2.503 / 2.585 |
| List of 100 records | 0.926 / 1.022 | 3.276 / 3.605 |
| Sorted keys | 0.966 / 0.976 | 0.990 / 0.986 |
| Custom default | 1.004 / 1.024 | 0.981 / 0.959 |

The first three workloads and single record improved on all eight CPUs
in both runs. Other ranges overlapped parity. The per-CPU ranges in
stats.py describe observed variation on a shared host. No energy data
were collected.

A [40-round repeat](controls.csv) measured 0.958x reuse for the batch
(range 0.834–1.120), 1.009x for sorting and 0.978x for the callback.
Keep the batch on the regression watch list. [SIGPROF samples](verified.txt)
list arm, field count, symbol, hits and total. The SIMPLE lazy arm spent
73/744 samples in vsize. Neither lazy profile sampled PyMethod_New.

## Reproduction

Use a fresh scratch directory prepared as in the parent experiment.
Copy this directory's files alongside ctor.so, sample.so, official_dumps.py
and v5/ctor.c, replacing the parent scripts in scratch only. Use Linux
x86-64 with CPUs 1–8, the parent's pyperf path and the current scanner.

```sh
export TREE PYTHONHASHSEED=1 PYTHONPATH="$MULTI/fixed/opt:$PYTHONPATH"
bash build.sh
"$TREE/python" check.py
bash count.sh
"$TREE/python" count.py
"$TREE/python" bench.py 109 >run1.csv
"$TREE/python" bench.py 357 >run2.csv
"$TREE/python" bench.py 477 controls >repeat.csv
for f in run1.csv run2.csv repeat.csv; do python3 stats.py "$f"; done
taskset -c 4 "$TREE/python" profile_dict.py
```

Install once per fresh module outside concurrent calls. Include assertions
in Python. The suite ran 259 tests with one skip and no failures. Extra
checks include direct evidence of guard hits and misses, mutated options,
class descriptors, replacement dictionaries, repeated cycle and error
recovery, reentrant callbacks, threading and collection. Arbitrary tracing,
modification of private module globals and free-threading are outside
the verified scope.
