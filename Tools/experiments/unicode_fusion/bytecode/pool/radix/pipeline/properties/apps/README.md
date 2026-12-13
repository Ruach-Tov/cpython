# Small-string application ensemble after Weave Prover and padding

Compare GIL CPython 3.16 at 061e71b and the [Pipeline build](../../README.md)
with identical -O2 -g0 configuration. The [original 13 applications](../../../ensemble/README.md)
include two Cave routes, six screen renderers and five library holdouts.
Six short formatting cases are separate, including the replay of 727
captured prompt inputs. The Cave routes do not use the replay formatter.
No JSON serialization step is added. The mortgage printer runs on stock,
Pipeline alone, and Pipeline plus the [Prover](../README.md) and
[compiled padding](../pad/README.md) adapters in memory. Only this last
variant changes the library path. No automatic adaptation is assumed.

[Summary](summary.csv) uses speed ratios above one for faster execution.
The adapted row compares the combined printer with stock. Increment compares
the combined printer with Pipeline alone. The two 14-case groups include
the unmodified or adapted printer respectively. Each application or route
has equal weight. For each CPU take the median of eight paired process CPU
time ratios after warmup, then the geometric mean across a group's cases.
Report median and extrema across five CPUs. Extrema are not confidence
intervals. Absolute times in cpu-*.csv are nanoseconds per output including
the applicable encoding or transcript collection. Setup and checking the
final batch against frozen hashes are outside timing. Worker order alternates
for the original cases. Printer order also rotates the third worker.

[Fresh workers](recheck.csv) use ten additional pairs per CPU for string
and float controls, Jinja and Digital Rain. The first three use longer
samples. Digital Rain regenerates the same 64-frame interval after warmup.
The shared host was noisy. Some rechecks and the separate allocation
probe overlapped the main experiment, with possible contention including
on CPU 4. Small differences need independent replication.

[Allocation counts](allocations.csv) are from one separate warmed batch,
per output. Requests and cumulative bytes cover MEM and OBJ, including
batch collection. They do not measure peak or resident memory. Hashes here
include an eight-byte length prefix for every output, including schedule.

## Replay

Use the parent build, printer dependencies and ensemble PYTHONPATH.
Set CONTROL and W to absolute paths to the stock and Pipeline executables.
Supply the parent _properties and ensemble _requests extensions.
Run from this directory with assertions enabled.

```bash
set -e
export CONTROL W WEAVE_MODE=indexed PYTHONHASHSEED=1 CACHES="$(mktemp -d)"
for cpu in 1 2 3 4 5; do python3 compare.py "$cpu" > "cpu-$cpu.csv"; done
python3 summarize.py
taskset -c 7 python3 allocations.py > allocations.csv
python3 recheck.py > recheck.csv
```
