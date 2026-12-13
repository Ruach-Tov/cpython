# Does Weave Pipeline change JSON serialization?

The 3.16 GIL builds at 061e71b, weave-native-arithmetic-v1 and
weave-pipeline-v1 have identical Modules/_json.c and Lib/json/encoder.py.
Neither compiler patch installs the separate v5 encoder. Profiling the
output batches saw zero Python json.dumps calls in each of 13 applications,
the two field replays and the schedule printer. This says nothing about
other paths in those programs.

## Results

[Wall times](pyperf.csv) use pyperf 2.11.0 and the unmodified pyperformance
bm_json_dumps workload. The initial five CPU aggregate measured 0.968×
stock for Weave (0.577–1.333). A second run in all six build orders gave
0.864× (0.667–1.372). On that second run adding the v5 compatibility
extension at -O3 gave 1.312× over Weave (1.089–1.720) and 1.178× over
stock (0.879–1.797). Wall times were too variable to resolve small changes.

[Process CPU cross-checks](paired.csv) use the same official input counts
plus captured app output. Each row gives the median of five CPU medians
of nine paired baseline/candidate ratios and the extrema, not confidence
intervals. Aggregate app rows take geometric means per CPU first.
The host was shared, with other tasks on different CPUs during some runs.

| Workload | Pipeline vs stock | Pipeline + v5 vs stock | Adding v5 to pipeline |
| --- | ---: | ---: | ---: |
| Official mix | 1.010× | 1.383× | 1.463× |
| EMPTY | 1.050× | 0.982× | 0.939× |
| SIMPLE | 1.048× | 1.213× | 1.153× |
| NESTED | 1.018× | 1.499× | 1.528× |
| HUGE | 0.971× | 2.025× | 2.038× |
| Single outputs, 13 apps | 0.994× | 2.360× | 2.359× |
| List of outputs, 13 apps | 0.988× | 2.968× | 2.916× |

This table uses -O2 for the v5 C translation units, matching the interpreter
optimization level. Its SIMD helper objects were reused. Ratios are paired
separately. EMPTY needs attention. At -O3 its incremental ratio was 1.001×.
The v5 build is an experimental adaptation, with a different encoder
implementation and build flags. It has only been checked on these payloads.

Rendering alone measured 1.004× stock across 13 apps (0.993–1.034).
Digital Rain measured 1.097× (1.029–1.127), the other twelve 1.002×
(0.985–1.030). The captured prompt replay measured 3.586×. The
serialization tests add a separate hypothetical step after rendering.
Single calls on 26-character prompts saw little change. Serializing 727
prompts as one list gave 3.222× over Weave. A list changes the JSON wire
format. Long transcripts are included in the 13-app means. The six
screen renderers alone reached 1.809× individually and 2.345× batched
over Weave. IPython and Jinja lists regressed to 0.732× and 0.844× at
-O2 but improved at -O3. The -O3 run also used a different order seed
and calibration, so it cannot isolate a compiler effect.

## Reproduction

Follow the [pipeline](../README.md) and [input](../../inputs/README.md)
setup. Export B as the absolute bytecode lab directory. For the rendering
rows use ../../ensemble/run.py time with stock, signed and pipeline in
that order, changing the second worker's WEAVE_PARSE expectation to true.
The successful runs used CPUs 1, 2, 6, 7 and 8. All 30 output hashes matched.

Use a disposable copy of the generated v5 split build from the JSON SIMD
experiment (SPLIT.md), including emit8.o and regpack.o. Copy this directory's
scripts there. Supply the official benchmark as official_dumps.py
(SHA-256 023c991ff827fdcbfcfb2b7e3cadf023352a61d1903643d8af0ef302a0db1bf7).
Use distinct bytecode caches and absolute paths. Never install the test
extension. The wrapper changes only three json.encoder bindings.

```bash
export TREE="$PIPELINE_TREE" PYTHONHASHSEED=1
OPT=-O2 bash build.sh
"$PIPELINE" -X pycache_prefix="$(mktemp -d)" payload.py
for cpu in 1 2 3 4 5; do
    O2=1 python3 paired.py "$cpu" "$STOCK" "$PIPELINE" "$PIPELINE" > "j-$cpu.csv" &
done
wait
```

For -O3 use a fresh directory, OPT=-O3 and unset O2. The captured data
file uses JSON here for portability. Each worker checks a batch digest
before timing. Every output digest agreed. The alternate runs use 5 ms
and 2 ms calibration targets respectively. For the balanced wall-time run
use the official script under stock and pipeline and combo.py under
pipeline with -O3 v5. Use -p 1 -n 5 -w 2 -l 5 --affinity=CPU, inheriting
PYTHONPATH, PYTHONHASHSEED and a build-specific PYTHONPYCACHEPREFIX.
On CPUs 1 through 6 use orders swv, wvs, vsw, svw, vws and wsv.
The initial wall run used 4 loops for the aggregate, 24 for EMPTY and
12 for the other cases with alternating stock/pipeline order on CPUs 1–5.
