# Guarded dictionary traversal for repeated JSON records

Linux x86-64 GIL CPython 3.16 experiment against the [pointer-array
version](../README.md) at 8b6c862. No application edits or changes to
the default interpreter build.

## What the program proves

Each field has two 16-bit operands, a physical dictionary slot and the
exclusive end of its literal prefix. The prefix holds the opening brace
or delimiter, quoted key and key separator. [Planning](plan.h) resolves
the first row in insertion order. Later rows must have the same exact
dict type, layout, live count and identical key objects at those slots.

* In combined tables, live entries appear in increasing slot order.
  Checking the greatest slot against the physical length bounds every
  load. Matching all keys at distinct slots accounts for every live
  entry, including when deletions have left holes.
* Split tables share keys but maintain insertion order per instance.
  Each order entry must also match before reading that instance's value.

[Emission](emit.h) and sizing load values directly. The fixed plan is
664 bytes on this build, including 512 literal bytes and 32 operations.
The separate value instruction stream and output still scale with input.
The encoder retains one matching prefix of four or more records per call.
A changed physical layout can end a run even if logical keys match.
Unmatched tails follow the ordinary visitor. A failed value plan
abandons the optimization before any custom callback runs.

This requires private CPython internals and the parent's GIL-held,
no-callback, no-GC-tracked-allocation interval. No slot is trusted across
calls. A free-threaded build is explicitly excluded. Limits include
2–32 exact unescaped ASCII keys, slot indices through 65535 and at most
2^20 candidate fields, subject to the existing instruction budget.

## Measurements

The [pilot](pilot.csv) packed a six-bit slot with a ten-bit end and
excluded general-key tables. That cost nearly half the throughput for
slot 64 and general tables. The final two-word form restored both.
Pilot data are historical. The reproduction script builds the final form.

[Paired measurements](pairs.csv) are ns per operation. Stock, compiler-only,
previous built-in and candidate workers rotated in randomized blocks on
six pinned CPUs, with process CPU time and output digests checked against
stock. Two 12-round sweeps covered 26 cases and two extra 24-round sweeps
covered seven controls. [Results](results.csv) separates the groups.
[Increment](increment.csv) pools rounds per case, takes the median paired
previous/candidate ratio per CPU and reports the median and range of
those six medians. Ranges show host variation, not confidence intervals.
These are known workloads on a shared host. The distribution includes
synthetic slot stress cases and cannot predict an application average.

| Case | Pooled vs previous | Main vs stock | Traced peak bytes before → after |
|---|---:|---:|---:|
| Starlette | 1.004× | 3.231× | 7,232 → 7,232 |
| 64 records | 1.009× | 4.071× | 7,214 → 5,230 |
| 32 columns | 1.052× | 3.531× | 53,737 → 37,417 |
| Shared keys | 1.071× | 3.646× | 4,518 → 3,046 |
| 2,049 records | 1.940× | 4.002× | 200,894 → 168,790 |
| Early mismatch | 0.966× | 2.131× | 5,078 → 5,078 |

[Peak bytes](memory.txt) include output, median of eleven warm tracemalloc
calls above baseline. Stack and untracked allocations are excluded.
The largest speedup reflects coverage. The previous plan rejected 8,196
slots because it retained at most 8,192 pointers. [Counters](counts.csv)
confirm all 2,049 rows ran here and both final-row layout changes
preserved 63 rows. The controls include slowdowns for distinct equal
keys (0.972×) and jsonpickle (0.985×). [Starlette sampling](star.txt)
put _PyDict_Next at 80/1253 vs 15/1250 samples with effectively unchanged
end-to-end time. Samples are approximate and do not measure energy.

## Verification

Build the parent records trial first, then run bash reproduce.sh in a
fresh copy with the parent's absolute FIELD, TREE, STOCK and LAZY paths.
The [layout tests](layout.py) added 4,800 differential cases to the
12,115 record and 201,343 scalar checks. Outputs and API checks matched
stock including a dev-mode run with UBSan on the combined translation
unit. [Boundary checks](boundary.py) confirmed slot 65535 admission,
65536 rejection, split order and layout changes, and a mutating default
callback. Isolated startup and three subinterpreters passed. JSON, CSV
and tomllib ran 434 tests with five skips and no failures. This is a
focused trial and does not establish full interpreter compatibility.
