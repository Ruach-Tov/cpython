# Restore the 3.16 encoder constructor in the v5 compatibility port

The original split port kept an older nine-argument constructor.
The 3.16 tree has an Argument Clinic vectorcall constructor and an
immutable encoder type. Reuse both, including validation and keyword
handling. The two-argument encoder instance call is unchanged.

In the [SIGPROF samples](samples.txt), convertitem and vgetargskeywords_impl
together account for 80/749 EMPTY and 49/748 SIMPLE samples in v5.
The revised counts are 27/746 and 17/744. These are sampled instruction
pointers resolved to nearby symbols, with no caller attribution.
SIMPLE also spends 38/748 in vsize and 97/748 across nested_plan and
np_* functions. The five-field record still benefits from planning.

## Paired process CPU time

Each column compares two encoders on the same 3.16 GIL Weave interpreter.
Use the median of the eight per-CPU median paired time ratios.
The host was shared. Ranges are extrema across CPUs, not confidence limits.

| Test | v5 / revised | stock encoder / revised |
| --- | ---: | ---: |
| Construction and disposal | 2.475 | 0.959 |
| Reuse EMPTY | 1.063 | 1.747 |
| Reuse SIMPLE | 0.998 | 1.794 |
| EMPTY dumps | 1.151 | 1.178 |
| SIMPLE dumps | 1.113 | 1.231 |
| EMPTY official repeat | 1.195 (1.053–1.504) | 1.128 |
| SIMPLE official repeat | 1.116 (0.979–1.266) | 1.437 |

The first [sweep](dict.csv) rotates order over 12 rounds. Setup uses
prebuilt arguments. Reuse calls the instance directly. The [repeat](repeat_dict.csv)
uses 30 rounds of the unmodified pyperformance 1.14.0 bench_json_dumps
function per case with its normal counts. NESTED and HUGE controls in
the first sweep gave 1.065 and 0.960 versus v5 with ranges crossing 1.

## Reproduce on Linux x86-64

Copy this directory and the parent build.sh into a scratch tree, preserving their relative paths. Set TREE to the absolute configured
3.16 interpreter directory, and place the generated v5 split sources
and objects in v5/ as in the parent README. Copy bm_json_dumps/run_benchmark.py
as official_dumps.py and put pyperf 2.11.0 on PYTHONPATH.
Set MULTI to Tools/experiments/json_segments/decode/multiformat (absolute).

```sh
export TREE PYTHONHASHSEED=1
(cd v5 && OPT=-O2 bash ../../build.sh)
cp v5/v5.so .
bash compile.sh
cc -O2 -shared -fPIC "$MULTI/profile/sample.c" -o sample.so
taskset -c 4 "$TREE/python" sample_dict.py stock v5 ctor
"$TREE/python" dictbench.py >first.csv
python3 summary_dict.py first.csv
export PYTHONPATH="$MULTI/fixed/opt:$PYTHONPATH"
"$TREE/python" repeat_dict.py >second.csv
python3 summary_dict.py second.csv
"$TREE/python" check_ctor.py
```

Use encoder-only bindings. Keep the c_encode_basestring aliases consistent
with the active functions for the identity test. With the current scanner
the suite ran 259 tests with one skip and no failures. Loading the
old split module wholesale also replaces the scanner and gives four
decoder failures. This directory is opt-in and leaves the parent build intact.
