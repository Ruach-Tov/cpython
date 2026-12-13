# Weave before bytecode integration

Freeze each output and inspect each workload independently. The 21 development
cases cover single fields, interactive prompts, two Cave sessions, six line
and screen renderers and eleven JSON shapes. Keep five validation cases out
of tuning decisions. Use them at milestones to test transfer to logging,
IPython pretty printing, Jinja2 HTML, Pygments highlighting and Rich tables.
They are known workloads, so passing them cannot prove generalization.

## Reading the baseline

Results per output on a shared AMD EPYC 9V74. CPU includes UTF-8 production
and collecting outputs. Cave is one complete session including game setup,
welcome, checkpoints and diagnostics. Its times differ from the isolated
play blocks in [CAVE.md](CAVE.md). Prompt uses 727 captured turn/room pairs.
Screen runs match the [discovery probe](SCREENS.md). JSON uses stock
json.dumps with ensure_ascii=False followed by strict UTF-8 encoding.

| Development case | CPU µs | Output bytes | Composition-only strings | Their payload bytes |
| --- | ---: | ---: | ---: | ---: |
| Four-digit integer | 0.252 | 4 | 0 | 0 |
| Cave prompt | 0.760 | 26 | 2 | 6 |
| tqdm | 31.0 | 103 | 19.9 | 249 |
| FIGlet | 125 | 242 | 77.5 | 1,543 |
| ASCII chart | 149 | 1,738 | 44 | 3,033 |
| Braille plot | 2,279 | 4,313 | 112 | 16,603 |
| Fire | 5,586 | 1,943 | 24 | 1,920 |
| Digital rain | 558 | 4,189 | 221.3 | 12,422 |
| Long Cave session | 50,841 | 76,218 | 2,634 | 329,041 |
| Perfect Cave session | 19,678 | 27,970 | 1,382 | 175,359 |
| JSON records | 2,371 | 153,146 | 16,384 | 94,778 |

[Development results](data_ensemble/dev-summary.csv) include all JSON
controls and [validation results](data_ensemble/holdout-summary.csv) are
kept separate. Every timed and instrumented batch matched its length-prefixed
SHA-256 across interpreters. The profiler recorded no lost events.

Digital rain has nearly three bytes of composition-only Unicode payload for
each output byte. The prompt has just six intermediate payload bytes across
two strings. Allocation and dispatch overhead may matter more than bulk copying
on those short fields. Fire constructs rows even though it executes no
formatting bytecodes. Use it to check for unrelated regressions.

## Measurement boundaries

* Stock CPython 3.12.16, five processes per suite pinned to CPUs 1–5,
  one warm batch then five measured batches per case per process, in fixed
  order. Report median process CPU nanoseconds per output and min/max across
  process medians. These are descriptive ranges. Timing excludes hashing,
  profiling, explicit pre-batch collection, initial imports, terminal display
  and pacing. Normal automatic GC remains enabled.
* One separate stock pass wraps the existing MEM and OBJ allocators during
  each batch. Calls include malloc, calloc and realloc. Requested bytes count
  the full new size on every realloc, even in place. Includes the result list
  and loop overhead. Excludes raw allocator calls, external allocators and
  free-list hits. Run in a disposable, single-threaded GIL process only.
* Another stock pass measures the largest per-call tracemalloc peak increase
  over the pre-call live baseline. peak_less_result subtracts the size of the
  returned bytes object for that call before taking the maximum. This is a
  proxy for temporary space, sensitive to frees, caching and tracing overhead.
  It is neither exact auxiliary space nor process RSS.
* [Shadow CPython 3.12.10](../unicode_shadow/README.md) records selected
  published string results. Composition-only means observed death after use
  in other strings without another detected access. Payload uses internal
  code-unit widths. edge_bytes sums observed source lengths times source
  width for tracked composition operations, including unresolved sources.
  It is a logical volume proxy. It cannot measure physical memory traffic,
  every conversion, repeated writes or all native accesses. Unresolved is
  the count of edges lacking a tracked published source. batch_pin_peak is
  the shadow model's partial peak retained payload across the whole batch.
  None of these metrics directly measures realizable savings.
* The top-level JSON string fast path bypasses publication hooks. Blank
  lifetime cells mean unavailable. Compare the corresponding single-element
  arrays to see the extra assembly step. A single emoji in the array gives
  a 524,296-byte intermediate for a 131,079-byte final UTF-8 result.

## Preserving prior implementations

[Paired historical controls](data_ensemble/history-summary.csv) compare
explicit producers with stock in randomized order on matching inputs.
Five processes, nine paired rounds per case. Report medians of within-round
stock/prior time ratios across rounds then processes. Each result is discarded
immediately, with a separate first-input peak measurement. Compare within
this experiment only. The Weave and native prompt speedups were 1.86× and
2.35×. v5 records were 3.29× faster. v5 accepts already bound encoder options
and emits UTF-8 directly, so these are API comparisons, not interpreter gains.

Repeated shared empty dictionaries varied from 0.62× to 2.42× across
processes. A [longer recheck](data_ensemble/recheck/history-summary.csv)
used 256 instead of 16 renders per timed batch. Shared dictionaries measured
1.50× (1.42–1.70×), distinct dictionaries 1.50× (1.34–1.66×).
Keep the short and long results. No new bytecode has been enabled.

## Reproduce and compare

Use a scratch copy on Linux with stock GIL CPython 3.12 and matching headers.
Build the shadow interpreter with development libraries including ncurses,
libffi and sqlite. Both interpreters need the same packages. The optional
history run requires the [v5 and common builds](COMMON.md) and their CPU
features. Omit V5 for stock and shadow measurements alone.

```sh
python3 -m pip install --target deps -r ensemble_requirements.txt
python3 -m pip install --target deps --only-binary=:all: --no-deps --require-hashes -r cave_requirements.txt
export PYTHONPATH="$PWD/deps"
export SHADOW=/path/to/shadow/python
# Optional after building v5 and running bash common.sh "$V5"
bash run_ensemble.sh results
python3 test_ensemble.py
python3 ensemble_compare.py data_ensemble results dev
python3 ensemble_compare.py data_ensemble results holdout
```

The comparator rejects altered output hashes or case sets. CPU ratios above
one and positive memory deltas warrant investigation. Overlapping ranges
are inconclusive. Confirm changes with paired builds on the same machine.
A gain in one case cannot cancel a loss elsewhere. No aggregate score or
automatic pass is assigned. A future opcode needs matching shadow hooks
before its intermediate counts are comparable.
