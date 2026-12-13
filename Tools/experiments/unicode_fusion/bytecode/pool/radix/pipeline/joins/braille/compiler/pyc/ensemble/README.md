# Application coverage after the first cached character compiler

Compare stock GIL 3.16 at 061e71b, [Weave Pipeline](../../../../../README.md)
and that same Pipeline executable with the [import hook](../README.md).
All used the same -O2 -g0 configuration. The large sweep keeps the
ordinary JSON encoder throughout. It does not enable the experimental
JSON v5 extension or bridge, chart rewrite or mortgage adapters.

The [summary](summary.csv) reports paired process CPU time ratios greater
than one for faster execution. For each of five pinned CPUs, three resident
workers run serially through all six orders for every case after warmup.
CPUs ran concurrently. Imports, compilation and final-batch hash checks
are excluded. Workers loaded 319 cached modules each in compiler mode.
Every measured final batch matched its frozen output. Absolute times
are separate medians in ns per output, including applicable encoding.
Take the median paired ratio per case and CPU, geometric mean across cases
per CPU, then median and extrema across CPUs. Estimates are independent,
so ratios need not multiply. Extrema are not confidence intervals.

The original 13 apps count two Cave routes, six screen programs and five
holdouts. Original 26 adds the padded integer, captured prompt and 11 JSON
controls. Original 30 adds four formatting controls. The 31st workload
is the 360-payment CLI printer. These equal weights measure throughput
ratios across workloads, not total time saved. The shared host was very
noisy. In particular the JSON group shifted despite no new specialized
sites. Do not infer that the compiler accelerated unaffected workloads.

[Stock](stock.csv), [Pipeline](pipeline.csv) and [compiler](compiler.csv)
audits measure MEM and OBJ requests and cumulative bytes per output from
one warmed batch outside timing. GC and freelists can affect those counts.
The last two columns count successful hits and bound-plan misses per
batch of the new import hook only. They exclude discovery, backoff and
pre-existing bytecode specializations. The compiler audit found one site,
Canvas.plot, with one binding and 16 successful renders on 16 frames.

[Focused check](focus/summary.csv) uses five CPUs one at a time, comparing
stock, compiler, and compiler plus two opt-in integrations, the
[printer](../../../../../properties/pad/README.md) and
[chart](../../../../README.md). The latter two are extra interventions,
not automatic optimizations. Braille and Digital Rain serve as repeats.
Do not splice individual rows into the primary geometric mean.

[Opportunity counts](opportunities.csv) use a separate profiling process.
They describe the specific inputs, not safety proofs or performance bounds.
The Jinja case uses the pure Python MarkupSafe fallback. Rich's table is
mutable. Guard contents and mapping behavior before eliminating work.
A fresh scan on every short string can itself be costly. FIGlet uses
trimmed lengths to find boundaries, and Pygments consumes splitlines(True)
with newline-specific trimming. Preserve Unicode breaks and empty inputs.

## Replay

Follow the parent build and dependency setup, including _requests,
_properties and _weave_joins. CONTROL and W are absolute paths to stock
and Pipeline. Use PYTHONPATH in this order: printer dependencies, screen
dependencies, holdout dependencies, Cave and finally the unicode_fusion
harness. The original run excluded the harness after a cold circular import.
The loader now excludes its own implementation. Build _boundary as in the
[parent instructions](../README.md). Set WEAVE_BROAD_AUDIT=1 for audit
compiler to include the harness root too. Run with assertions.

```bash
set -e
export CONTROL W WEAVE_MODE=indexed PYTHONHASHSEED=1 CACHES="$(mktemp -d)"
for k in stock pipeline compiler; do
    exe="$W"
    if [ "$k" = stock ]; then exe="$CONTROL"; fi
    "$exe" -X pycache_prefix="$CACHES/$k" run.py audit "$k" > "$k.csv"
done
for i in 1 2 3 4 5; do python3 run.py "$i" > "cpu-$i.csv" & done
wait
python3 summarize.py
for i in 1 2 3 4 5; do python3 focus.py "$i" > "focus/cpu-$i.csv"; done
python3 summarize.py focus
"$W" -X pycache_prefix="$CACHES/compiler" opportunities.py > opportunities.csv
```
