# Cache-free Weave across the ensemble

Only Digital Rain showed a repeatable incremental application win. In the
[main run](summary.csv) its speedup was 1.121× against stock and 1.077×
against indexed Weave, the build immediately before slice parsing and
radix rendering. The [fresh process repeat](recheck.csv) gave 1.133×
and 1.136× respectively. Every CPU median favored fusion both times.
These comparisons include all changes since indexed and cannot isolate
the effect of deleting the optional caches alone.

| Workloads | Count | Stock / current (range) | Indexed / current (range) |
| --- | ---: | ---: | ---: |
| Original development and validation | 26 | 1.093 (1.083–1.120) | 1.013 (1.002–1.036) |
| Applications | 13 | 1.023 (0.995–1.056) | 1.013 (0.991–1.069) |
| Applications excluding Digital Rain | 12 | 1.011 (0.985–1.050) | 1.010 (0.987–1.065) |
| Screen renderers | 6 | 1.049 (0.996–1.109) | 1.025 (1.000–1.067) |
| Library holdouts | 5 | 1.018 (1.003–1.037) | 1.021 (0.970–1.051) |
| JSON controls | 11 | 1.002 (0.987–1.010) | 1.008 (1.002–1.011) |
| Extended with four formatting controls | 30 | 1.129 (1.123–1.150) | 1.008 (1.004–1.035) |

The 26 include the 13 applications, the JSON controls using the stock
serializer, a padded integer (2.217× stock) and the encoded prompt replay
(3.621× stock). The latter two dominate the geometric mean. The prompt
replay uses captured input pairs. Both actual Cave routes use the original
prompt and executed no Weave instructions in the measured region.

[Instruction monitoring](coverage.csv) saw WEAVE_PARSE only in Digital
Rain, 19,695 times in 64 frames. These are instruction executions.
Monitoring can force fallback and does not count successful fast paths.
An independent [allocation run](memory.csv) measured exactly 19,695 fewer
allocator requests than indexed in that batch. Requests per frame fell
from 1,735 stock to 1,325 indexed to 1,017 current. Requested bytes per
frame fell from 201,340 to 183,490 to 170,257. These are cumulative
requests, distinct from peak or resident memory. No other workload saved
requests relative to indexed. The perfect Cave route added one request.

Pygments measured 1.058× indexed in the full run, 0.884× in the parallel
repeat and 1.061× in a [serial repeat](lexer.csv). It executed no Weave
instructions. The emoji JSON control measured 0.958× indexed and 0.930×
on repeat, with the repeat spanning 0.685–1.024× and unchanged allocation
counts. Keep watching it. The empty-list JSON and string-only control
gains also failed to hold up. Small changes on this shared host remain
unresolved.

## Reproduce

Follow the [parent](../README.md) and [build notes](../../../BUILD.md)
for the GIL builds at weave-baseline-v1 (061e71b, 3.16.0a2+dev, GCC
14.2, -O2 -g0, no PGO or JIT), dependencies and allocator extension.
Use the indexed tree without fuse.patch. In a separate copy apply
radix.patch, unbox.patch and [remove-caches.patch](remove-caches.patch)
in order before regeneration. This final patch deletes both result
caches while retaining pooled format programs. The executable TLS segment
falls from 5,240 to 48 bytes on this build. The focused tests ran 39
with one skip and the CPython subset ran 1,213 with 12 skips, no failures.

From this directory with the three absolute interpreter paths set, run

```bash
set -e
export PYTHONHASHSEED=1 CACHES="$(mktemp -d)"
run_case() {
    python3 run.py "$1" "$2" "$STOCK" "$INDEXED" "$CURRENT" > "$3.csv"
}
run_case memory 6 memory
run_case coverage 6 coverage
for mode in time recheck control lexer; do
    prefix=$mode
    if [ "$mode" = time ]; then prefix=cpu; fi
    for cpu in 1 2 3 4 5; do
        run_case "$mode" "$cpu" "$prefix-$cpu"
    done
done
python3 report.py
```

Each CPU runs three resident workers, one timed at once, with a warmup
and nine matched rounds in balanced rotating order. Separate CPUs ran
concurrently for parts of the original study, including the repeats
except the serial lexer check. The recipe above serializes CPUs.
Process CPU time includes output collection and applicable encoding.
Setup and SHA-256 checking of the final batch of each measurement are
outside timing. All 30 outputs matched frozen references across builds.
[Summary](summary.csv) times and allocator metrics are per output.
[Groups](groups.csv) use equal weights. Take the median paired ratio per
CPU and case, then geometric mean across cases within CPU, then median
and extrema over five CPUs. Ranges describe variation, not confidence
intervals. Values above one favor the current build.
