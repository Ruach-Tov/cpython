# Profiling the mortgage printer, ASCII chart and Braille plot

These are the [original 360-payment printer](../../inputs/README.md)
and the two [original screen workloads](../../../../../screen_probe.py).
Each screen batch contains 16 sine curves, each with 68 points.
The GIL stock 3.16 control and [Weave Pipeline](../README.md) both
matched the frozen hashes including UTF-8 encoding. Neither workload
family invokes the opt-in JSON bridge. No app or interpreter edits here.

## Findings

* The mortgage printer passes 1,443 exact floats through tabulate's
  _to_str for the tab-separated plain_text used for ANSI and multiline
  detection. All 1,443 return to _format for display with comma grouping
  and two fractional digits. These representations differ. A useful
  experiment would prove the absence of control characters for exact
  numbers before rendering them, while still checking text and boundaries.
  This would require proving what consumes the joined string. It is
  unsafe to skip arbitrary user conversions. _to_str took 12.35% of
  Weave samples and _format 11.22%. Padding took another 10.60%, with
  1,810 calls across just three alignment and width combinations.
  _more_generic, which rebuilds two small dictionaries for type ranking,
  alone took 14.75%. The amortization generator took 2.02%.
* The ASCII chart scales 135 points per output including the first tick
  and two endpoints for each segment. Scaling and clamping together took
  27.27% of samples. The label expression at line 171 took 12.04% and
  the row join, rstrip and final join at 214 took 12.84%. Of 27,808
  characters across row strings, 5,130 were stripped. A row builder
  could keep the last non-space position. Preserve Unicode whitespace,
  custom formatting, error order and iterator semantics. Endpoint reuse
  would also require guards against changes to inputs or call targets.
* Plotille creates 1,280 Dots per frame. Canvas and Dots initializers
  together accounted for 30.42% of Weave samples. The row generator,
  Dots.__str__, color_kwargs and color collectively took 25.98%.
  Across 20,480 calls, color always returned the identical input object.
  17,794 cells were U+2800 (a Braille blank, significant for layout).
  Test direct emission of runs of identical glyphs separately from
  object construction. Identity returns alone cannot prove a call is
  safe to elide, especially with dynamic color functions or subclasses.

## Interpreting the data

[First timings](summary.csv) overlapped sampling workers on different
CPUs. [Repeat timings](repeat/summary.csv) ran alone in reverse CPU order.
Both use serial alternating stock and Weave workers per CPU for 12 paired
rounds, measuring process CPU time per output, excluding imports, warmup
and collection before the timer. Printer timing includes parsing CLI
arguments and capturing stdout. Screen timings include rendering and
encoding. No terminal I/O. Ratios summarize paired stock / Weave times
by median within CPU then across CPUs. Low and high are CPU median
extremes. Separate absolute medians need not give the paired ratio.
Allocator probes ran separately and saw equal request counts.
Host variation is large. Braille reversed direction between runs.
These measurements do not establish a reliable speed change.

[Sample shares](samples.csv) count the interrupted Python frame at
SIGPROF delivery, at least 4,000 observations per case per interpreter.
Python handles pending signals at safe points, so C work can be charged
to a nearby line. These are approximate locations, not native timings.
Use the calls CSVs for counts. cProfile timing overweights frequent
short calls and inclusive times overlap. [Value counts](detail.csv)
were collected separately via setprofile and matched on both builds.

## Replay

Use the parent build and environment including _requests, the printer
and screen dependencies, and absolute paths for STOCK and PIPELINE.
Run from this directory without Python optimization flags so assertions
remain active. Use available CPU numbers on your host.

```bash
set -e
export PYTHONHASHSEED=1 WEAVE_MODE=indexed CACHES="$(mktemp -d)"
for label in stock weave; do
    exe="$STOCK"; index=0
    if [ "$label" = weave ]; then exe="$PIPELINE"; index=1; fi
    for mode in calls lines; do
        "$exe" -X pycache_prefix="$CACHES/$index" profile_apps.py "$mode" > "$label-$mode.csv"
    done
    "$exe" -X pycache_prefix="$CACHES/$index" detail.py > "$label-detail.csv"
done
diff stock-detail.csv weave-detail.csv
cp weave-detail.csv detail.csv
mkdir -p repeat
for i in 1 2 3 4 5; do
    python3 profile_apps.py pair "$i" "$STOCK" "$PIPELINE" > "cpu-$i.csv"
done
for i in 5 4 3 2 1; do
    python3 profile_apps.py pair "$i" "$STOCK" "$PIPELINE" > "repeat/cpu-$i.csv"
done
python3 report.py
python3 report.py repeat
```
