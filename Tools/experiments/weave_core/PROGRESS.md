# Arithmetic continuations

Weave Core now preserves progress through integer arithmetic overflow
in all 16 bindings. The bytecode and binding syntax stay unchanged.
The following native call previously declined and forced Python replay.

```python
import weave

p = weave.compile("quantity * price")
rows = [dict(quantity=2, price=7), dict(quantity=2**62, price=7),
        dict(quantity=3, price=5)]
assert p.bind("dict", "sum").native(rows) == 14 + (2**62)*7 + 15
```

## Two independent transitions

1. **An expression overflows.** The interpreter keeps its live signed
   operands until the checked operation succeeds. On overflow it boxes
   the live stack, resumes at the failing instruction and evaluates the
   remaining instructions of that expression with exact Python integers.
   The specialized two-load product enters the same continuation. The
   next output or row starts in native arithmetic again.
2. **Only the running sum overflows.** The previous subtotal moves
   into an exact integer carry. The triggering value starts a fresh
   native subtotal. Subsequent small products can still accumulate
   without Python objects. The sum destination joins the two at finish.

Row writers reset both components before each row. Integer text uses
CPython decimal formatting on promoted results, preserving digit limits.
Arrays round the exact value to binary64 at the destination and can
raise OverflowError if it cannot be represented as a finite float.
The optional carry belongs to the invocation, never the compiled plan.
Stack rows use the GCC/Clang cleanup attribute. XML releases owned
integers with its target, including when parsing fails.

[Implementation](continuation.h) · [Integration patch](continuation.patch)

CSV and XML now admit signed 19-digit integers in range. JSON also
accepts the signed minimum in the direct integer capture path. Unsupported
input representations, including values already beyond the signed
range on input, can still cause full replay. This is a continuation
for arithmetic, not a general recovery mechanism for arbitrary callbacks
or parser errors. The separate invoice source compiler is unchanged.

## Evidence

The [counter build](verify_progress.py) checks one overflowing product
at positions 1, 513 and 1,024. For every binding it records 1,024 rows,
one promoted expression and 1,023 successful native multiplications.
The compound test retains a left operand while the right subtree
overflows. Its counters verify that successful prefix operations execute
once. A separate sum test overflows the accumulator and cancels to zero.

The additional suite passed 3,968 native comparisons plus error and
ownership checks. The existing 3,328 core comparisons, 1,600 text
comparisons and 480 matrix comparisons passed. The two core suites
also passed with ASan and UBSan on the extensions, leak detection off.
The JSON, CSV and ElementTree suites ran 959 tests with 18 skips.

## Timing, 1,024 rows

The [v1 comparison](progress.csv) isolates the cost of replay in
40f5735. Its fallback interprets the logical expression in Python for
every row. The [ordinary comparison](ordinary.csv) uses direct Python
arithmetic and standard-library readers and writers. These are separate
paired sweeps. Do not interpret speedups against replay as speedups
over ordinary Python.

| Final product overflows | vs v1 | vs ordinary Python |
|---|---:|---:|
| Dictionaries to JSON | 30.77× | 3.94× |
| JSON to JSON | 16.18× | 4.39× |
| CSV to sum | 122.59× | 46.86× |
| XML to array | 7.17× | 2.50× |

Equal-weight geometric means of the 16 median ratios against v1 were
27.46× for first-row overflow, 28.11× for middle, 27.48× for last and
10.97× for every row. Normal inputs averaged 1.057× after simplifying
unconditional decisions and resetting only one subtotal for single
outputs. XML to JSON was 0.957× on normal inputs. When every product
overflowed, dictionary summation was near parity with ordinary Python
(1.008×, CPU medians 0.949–1.075×).

[Harness](bench_progress.py) · [v1 pairs](progress-pairs.csv) ·
[Ordinary pairs](ordinary-pairs.csv)

Both workers used the same stock Linux x86-64 GIL 3.16 executable.
The synthetic product overflow is 10^12 times 10^12. The carry-only
case adds 10^16 per row. Each paired sweep uses eight rounds on each
of four CPUs, swapping order in randomized pairs. The reported ratios
are medians of per-CPU median paired CPU time ratios. Ranges show
CPU variation on a shared host. Each batch checks its last output
against the reference outside timing. Imports, inputs, compilation
and binding are excluded.

Follow the [build instructions](README.md) in a separate v1 checkout
at 40f5735 and in this checkout. Run in the current directory with W
set to the absolute stock interpreter path.

```bash
bash build.sh
bash check.sh
BASE=/absolute/path/to/v1/Tools/experiments/weave_core/clean python3 bench_progress.py >progress.csv
ORDINARY=1 python3 bench_progress.py >ordinary.csv
```
