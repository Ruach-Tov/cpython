# Subscription in Weave

These are incremental experiments on [pooled Weave](../README.md).
Start with **indexed**. It is a one-condition eligibility change and
retains the interpreter's adaptive subscription. Keep the other variants
separate while investigating their fallback costs.

* [index.patch](index.patch) lets a subscription supply a field. VISIT
  emits CPython's normal subscription machinery before WEAVE_FIELD at
  each site. Keys, slices, lookups and observable formatting still execute
  in order. Only supported exact built-ins defer their rendering.
* [fuse.patch](fuse.patch) adds three tier-one instructions and private
  bytecode magic 53711. For a name with a literal nonnegative compact
  integer key, WEAVE_SUBSCR combines retrieval and the field guard. It
  reads an in-bounds exact tuple directly. All other containers and
  out-of-bounds reads go through PyObject_GetItem. Dynamic keys, slices
  and complex sources stay on the original subscription path. The
  immutable operand contains the key and pooled format program.
* The same patch emits WEAVE_SAVE and WEAVE_REUSE for disjoint pairs of
  adjacent fields reading the same function local with the same constant
  index, allowing literal separators. Only an exact tuple containing a
  selected exact compact integer qualifies. The frame holds a temporary
  strong reference to the tuple. It reloads the local and compares identity
  before skipping a read. A miss performs the second lookup. Each field
  still has its own format program. No reuse crosses a call to this f-string.
  [disable_reuse.patch](disable_reuse.patch) disables pair selection for
  the fusion-only control.

For example, the two reads in `f'{a[0]:03d}/{a[0]:04d}'` can share the
integer while rendering different widths. A tuple subclass, int subclass,
mutable mapping or custom container must still observe normal callbacks.
The prototype can change transient reference counts, tracing instruction
boundaries and diagnostic source spans. The combined instruction uses
the subscription's source span for both lookup and formatting errors.
The tests check exception types, arguments and callback order. They do
not establish full debugger or traceback equivalence.

## Measurements

The [five-build comparison](summary.csv) uses the same GIL-enabled
3.16.0a2 baseline and build options as the [application suite](../baseline/README.md).
The pooled column in the CSV identifies the previous experimental build.
The numbers below are speedups over stock.

| Case | Indexed | Fusion only | Fusion with reuse |
| --- | ---: | ---: | ---: |
| Three tuple elements | 1.49× | 1.52× | 1.54× |
| Same tuple index, two widths | 3.68× | 3.75× | 3.89× |
| Same tuple index eight times | 1.92× | 1.98× | 2.13× |
| List, two widths | 3.82× | 3.63× | 3.47× |
| Dict, two widths | 3.46× | 3.34× | 3.46× |
| Python __getitem__, two widths | 3.32× | 2.27× | 2.20× |
| Dynamic key | 1.46× | 1.48× | 1.47× |
| TerminalTextEffects color helper | 1.12× | 1.11× | 1.19× |
| Digital rain, complete frame | 1.03× | 1.05× | 1.03× |

The eight-read case gained 1.086× (1.039–1.184) from reuse over fusion
alone. The two-read ratio of 1.045× (0.892–1.102) was inconclusive. In
the Python __getitem__ case, reuse versus indexed was 0.684×
(0.602–0.765), about 46% more CPU time. The fused fallback calls
PyObject_GetItem directly and loses the ordinary specialized subscription
path. The timings alone cannot isolate every source of that cost.

On digital rain the three new variants each removed about 410 allocator
requests and 17,851 requested bytes per frame (23.7% and 8.9%). These
are cumulative request counts and volume, not peak memory. The replay
executed 6,565 builds over 64 frames, covering 26,260 of 46,126 original
fields, including 19,695 indexed fields. All three indices in each RGB
triple differ. No reuse instruction executed in this replay. The reuse
build's 1.028× frame ratio spanned 0.946–1.087×. Do not attribute
differences between these two fused binaries on this case to memoization.

The [separate application comparison](indexed/summary.csv) ran the
indexed version against stock, with the old harness label pooled denoting
indexed. Its geometric mean over thirteen applications was 1.024×
(0.983–1.040), with no clear ensemble-wide gain. The other two variants
ran the full transcript and [site](reuse-sites.csv) checks separately.
All fifteen original output hashes matched in all three versions.

## Protocol and checks

Five CPUs, five long-lived workers per CPU, one warm batch and a separate
allocator batch before ten timed batches. The worker order rotates so
each build occupies each position twice. Use process CPU time including
the call wrapper and retained output list. Digital rain includes UTF-8
encoding, all other microbenchmarks return Unicode. Input setup, frame
warmup and hashing are untimed. Ratios are medians of five per-CPU median
paired ratios. Min/max are descriptive ranges over those CPUs. Timing
on a shared machine was noisy and some builds and tests overlapped.
Raw results are split into cpu-1.csv through cpu-5.csv. Round -1 is
the allocator pass. Requests and bytes include the list.

The reuse build passed [30 focused tests](test_index.py) with the debug
allocator and the previous 12 CPython test modules (1,213 tests run, 12
skipped). Indexed and fusion-only each skipped the reuse-only rebinding
test in the focused run. [verify.py](verify.py) produced the same digest
on all five interpreters for 500 generated expressions across ten input
types, covering output, exception arguments and callback logs.
An initial test-extension build exposed that the inline helper also
belongs in the test evaluator. Moving it to ceval_macros.h fixed that.
The timed and corrected fused executables had byte-identical .text
sections for both variants.

## Reproduce

Follow [the pooled build](../README.md) with fresh trees, applying
index.patch after pooled.patch in every new tree. Then apply fuse.patch
in the fusion and reuse trees, and disable_reuse.patch in fusion alone.
Regenerate cases and build as before. Use separate fresh caches even for
interpreters with compatible bytecode. Use the parent suite dependencies,
PYTHONPATH and allocator module. From this directory with absolute paths
to all five binaries run

```sh
export PYTHONHASHSEED=1 CACHES="$work/subscript-caches"
for mode in indexed fusion reuse; do
    exe="$work/$mode/python"
    WEAVE_MODE=$mode PYTHONMALLOC=debug "$exe" -X dev -X pycache_prefix="$CACHES/test-$mode" test_index.py
done
for exe in "$STOCK" "$POOLED" "$INDEXED" "$FUSION" "$REUSE"; do "$exe" -I -B verify.py; done
python3 bench.py "$STOCK" "$POOLED" "$INDEXED" "$FUSION" "$REUSE" > timings.csv
python3 bench.py timings.csv > summary.csv
PYTHONPYCACHEPREFIX="$CACHES/fusion" "$FUSION" sites.py > fusion-sites.csv
PYTHONPYCACHEPREFIX="$CACHES/reuse" "$REUSE" sites.py > reuse-sites.csv
```

To repeat the separate indexed suite use [baseline instructions](../baseline/README.md)
with TRIAL set to INDEXED, omit the optional recheck, and use an empty
output directory. To reconstruct timings.csv from the committed data run

```sh
{ head -1 cpu-1.csv; for f in cpu-*.csv; do tail -n +2 "$f"; done; } > timings.csv
```
