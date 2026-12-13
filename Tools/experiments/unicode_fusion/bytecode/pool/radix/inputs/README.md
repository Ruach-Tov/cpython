# Weave input experiments and a business report

[Current Weave](../ensemble/README.md) recognizes explicit-base slices.
The optional [implicit decimal patch](implicit.patch) adds one-argument
calls such as `int(s[11:13])`. It keeps the same runtime guards and
private instruction. On failure a one-argument call stays a one-argument
call, including shadowed builtins and custom subscriptions. Use separate
pycache roots because code generation changed even though the instruction
encoding did not. This patch is a candidate for further testing.

## From text to Python values

Each input kernel processes 4,096 in-memory records. All timings include
the result list. Speedups are median stock CPU time divided by experimental
time within matched rounds, summarized first per CPU then across five CPUs.
The ranges below are extrema of CPU medians, not confidence intervals.

| Workload | Current vs stock | Candidate vs stock | Candidate range | Stock → candidate allocation requests |
| --- | ---: | ---: | ---: | ---: |
| Timestamp to seconds | 1.01× | 2.63× | 2.28–3.11 | 16,255 → 3,967 |
| Same with explicit 10 | 2.66× | 2.51× | 2.40–3.45 | 16,255 → 3,967 |
| Fixed decimal fields, x * 3 + y | 1.00× | 2.27× | 2.08–2.67 | 12,228 → 4,036 |
| Same with explicit 10 | 2.36× | 2.40× | 2.23–3.37 | 12,228 → 4,036 |
| Hex packet, x * 3 + y | 2.50× | 2.26× | 2.08–3.88 | 12,228 → 4,036 |
| CSV reader and score | 0.98× | 0.96× | 0.87–1.02 | 28,620 → 28,620 |
| JSON objects with numeric values and score | 1.03× | 1.07× | 1.01–1.28 | 36,678 → 36,678 |
| JSON strings with explicit decimal slices and score | 1.87× | 1.89× | 1.75–1.93 | 16,367 → 8,175 |
| Hex to list of exact Python integers | 2.01× | 2.04× | 1.50–2.48 | 8,131 → 4,035 |
| Hex to padded decimal labels | 4.17× | 3.89× | 3.58–5.40 | 16,423 → 4,135 |
| Amortization CLI, one 360-payment schedule | 1.01× | 1.04× | 1.01–1.08 | 31,432 → 31,432 |

Only timestamp and fixed decimal with omitted base gain new coverage.
The candidate beat current Weave by 2.58× and 2.28× respectively. All
other candidate/current ranges include parity. CSV fields have already
been materialized. The numeric JSON workload decodes in the ordinary
decoder. Neither uses WEAVE_PARSE. The gain on JSON strings is in the
subsequent field processing. No ML training or energy was measured.

[Isolated diagnostics](count.csv) count nontrivial substring paths and
calls to long_alloc and _PyLong_FromMedium, including reuse. The final
column counts calls to PyObject_Malloc inside just these two helpers.
Other allocation paths exist. These counts differ from the MEM and OBJ
allocator requests and cumulative requested bytes in [summary.csv](summary.csv).
For timestamps the candidate removed all 12,288 substring paths. Parsed
fields fit CPython's small-integer pool. Arithmetic still consumes Python
integers. For the boxed ID list, each of 4,096 IDs still needs an integer
object and 3,996 malloc calls remain in both builds. The direct rendering
case bypasses all 4,096 parse constructions on the candidate.

[Consumer distances](consumers.csv) use static stock bytecode and known
straight-line expressions, with multiplicities from the input sizes.
They are not a general escape analysis. In the score expressions one
constant load separates the first conversion from multiplication. The
second conversion feeds addition immediately. The list needs an object.
Keeping a native partial product alive across the second parse would
require preserving fallback, exception ordering and stack ownership.

## Screen and application profile

[Stock instruction and call counts](patterns.csv) cover the original 30
cases and the new printer. Each row counts a tracked operation or a pair
of successive tracked operations in one activation. Other operations
may intervene. Pairs do not establish shared operands. Calls in C,
operator concatenation, percent interpolation and untracked methods can
be missed. Counts are per batch and do not indicate CPU share.

* Each Cave route includes data loading. In data.py, parse performs
  1,795 strip → split pairs, 4,470 lstrip → isdigit pairs and 3,241
  isdigit → int pairs. The actual predicate strips leading minus signs.
  It can accept strings that int rejects, including multiple signs and
  some Unicode digits. Preserve that behavior.
* ASCII charts join and trim 352 rows in 16 plots. The business report
  joins, adds delimiters and trims 363 rows. A guarded join followed by
  trailing whitespace removal has two independent callers.
* The printer also calls format on numbers 1,443 times, applies 1,448
  left pads and 362 right pads, and strips 1,805 cells for alignment.
  Column widths depend on other rows. Measure numeric rendering and
  alignment separately before trying to fuse them.
* Figlet runs 1,320 joins in its character update and 708 paired trims on
  different buffers. Fire joins 384 canvas rows. Pygments runs 2,592
  splitlines calls and 2,592 line trims. Rich calls translate 2,736 times.
  Jinja's pure Python MarkupSafe fallback performs 8,640 replacements.
  Native MarkupSafe may have a different profile. Keep these validation
  workloads separate from tuning decisions.

## Reproduction

Follow the [cache-free build](../ensemble/README.md) at 061e71b, GIL
3.16.0a2+dev, GCC 14.2, -O2 -g0. Build a third copy with implicit.patch
on top of the cache-free tree. Use the parent suite's PYTHONPATH with
_requests and dependencies, adding the unmodified
[amortization package](https://github.com/roniemartinez/amortization/tree/8722a98846830e4e2467577f746f6aa14ef082cd)
and [tabulate v0.9.0](https://github.com/astanin/python-tabulate/tree/v0.9.0)
with wcwidth 0.9.6. The printer is a published business example. Author
accounting credentials were not established. The timed main function
includes argument parsing, calculation, tabulation, stdout capture and
encoding. No terminal latency or interpreter startup is included.

From this directory, set absolute paths to the three executables and
two additional diagnostic builds (stock and implicit with count.patch).

```bash
set -e
export CACHES="$(mktemp -d)" PYTHONHASHSEED=1
"$STOCK" -X pycache_prefix="$CACHES/profile" patterns.py > patterns.csv
"$STOCK" -X pycache_prefix="$CACHES/profile" consumers.py > consumers.csv
PYTHONMALLOC=debug "$IMPLICIT" -X dev -X pycache_prefix="$CACHES/tests" test_decimal.py
for cpu in 1 2 3 4 5; do
    python3 bench.py "$cpu" "$STOCK" "$CURRENT" "$IMPLICIT" > "cpu-$cpu.csv"
done
python3 report.py
python3 count.py "$COUNT_STOCK" "$COUNT_IMPLICIT" > count.csv
```

Each CPU runs three serially timed resident workers with balanced order
across nine rounds following warmup. Data generation and separate
allocation and digest checks are outside timing. The driver checks all
three output digests per case and CPU and checks independent expected
values for input kernels. Absolute times are medians of CPU medians per
record or schedule. Ratios use paired rounds so can differ from ratios
of absolute times. Shared host, some concurrent checks on other CPUs.
The candidate passed five new tests plus the 39-test parent suite
(one skip) and the 1,213-test CPython subset (12 skips). All 30 prior workload hashes matched in a separate candidate replay.
