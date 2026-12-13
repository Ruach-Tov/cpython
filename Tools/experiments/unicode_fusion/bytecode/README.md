# Weave in the CPython f-string compiler

The [compiler patch](weave.patch) runs ordinary f-strings without importing
an extension. Apply [relaxed.patch](relaxed.patch) afterwards for the
temporary-reference variant. These are isolated experiments against
weave-baseline-v1 (061e71b). The branch's normal interpreter remains unchanged.
See [build and reproduction instructions](BUILD.md).
The [pooled field experiment](pool/README.md) adds shared format programs
and direct constant operands on top of the temporary-reference variant.

## Execution model

For a prompt such as `f'[turn {t:03d} | room {r:03d}] >>> '`, the compiler
places a tuple in co_consts. Its entries are literal Unicode strings and
integer minimum widths, in source order. A normal marshal round trip stores
the plan in the .pyc. No values from a particular call are cached.

1. The compiler examines the complete joined string before emitting instructions.
   The initial subset uses simple names without conversions, with an omitted
   spec or fixed decimal specs like d, 03d and 064d. It accepts at most 16
   parts. A lone field needs a padded decimal width greater than one.
2. Each WEAVE_FIELD runs at the original formatting location. It retains an
   owned operand for a supported exact compact integer or exact plain string.
   Everything else goes through PyObject_Format immediately. A formatter
   that raises prevents later name lookups. A formatter that changes a
   later binding is observed. There is no whole-expression retry.
3. BUILD_WEAVE consumes the operand stack and plan, determines length and
   Unicode width, and fills one final str. A single eagerly formatted result
   is returned unchanged. The compact-integer kernel emits digits backwards
   directly into Unicode storage. Other fields can still allocate temporary
   strings. The 16-entry stack array has a fixed cost outside tracemalloc.

The two instructions are Tier 1 only. This prototype specializes the earlier
Weave model to a small self-contained tuple representation. It does not call
the private extension, change the str layout, generate LLVM, fuse encode(),
or install a Tier 2 optimizer. Unrecognized expressions use ordinary code
generation. Nested f-strings can independently qualify.

## Temporary ownership

A one-element tuple around a spec marks a non-final field. The conservative
build immediately formats non-immortal integers at these sites, since a later
callback could see a change in refcount. The relaxed build uses the same tape
and holds a strong reference to any exact compact integer. Python code can
see one additional reference while formatting a later field. The reference
is released on completion or unwinding. This is the variant to explore next.

[Three-way measurements](raw/retention-summary.csv) use the same two-integer
prompt shape, with 727 Unicode results per batch and no UTF-8 conversion.
Each of five CPUs ran 15 shuffled rounds in persistent processes. Ratios are
medians of within-round ratios, aggregated across CPUs. Counts include the
result list. Control is the original fork, TRIAL the conservative build,
RELAXED the temporary-reference build.

| First argument | Conservative vs control | Relaxed vs control | Relaxed vs conservative |
| --- | ---: | ---: | ---: |
| 0–726 | 4.47× | 4.28× | 0.97× (0.92–1.06) |
| 1,000,000–1,000,726 | 1.50× | 4.49× | 2.79× (2.33–3.49) |

The first range is within this build's immortal small-integer cache. For
the second range, requests per batch fell from 3,580 to 2,206 to 752 and
requested bytes from 227,010 to 167,201 to 97,409. These are MEM and OBJ
allocator requests, including full realloc sizes. They are not physical
memory traffic or energy measurements.

## Development ensemble

The [full comparison](raw/summary.csv) uses the conservative variant and
the untouched fork. CPU figures include the UTF-8 step and output collection.
Five CPU-pinned process pairs each ran five measured rounds after warmup.
We report median per-process times and median paired speedups. Ranges are
min/max process ratios, not confidence intervals. The host was shared and
noisy. The [focused follow-up](raw/focused.csv) alternates two warm workers
on one CPU, drops each result immediately and uses 15 randomized pairs per
CPU. It is more informative for the small cases.

| Focused case | Speedup | Process range |
| --- | ---: | ---: |
| Padded integer | 2.26× | 2.14–2.58× |
| Cave prompt | 3.32× | 3.20–3.46× |
| Bracketed padded integer | 2.72× | 2.32–2.77× |
| Bracketed default integer | 1.29× | 1.16–1.41× |
| Two strings | 0.98× | 0.92–1.02× |
| Float | 1.00× | 0.87–1.06× |
| tqdm | 1.02× | 0.93–1.04× |

The prompt averaged 5.91 vs 2.03 allocation requests, 359 vs 189 requested
bytes and 155 vs 126 peak traced bytes. The first pilot excluded single
fields. Its [long integer recheck](pilot/control.csv) showed 0.90× although
that case never reached Weave. The cause is unresolved. After extending
eligibility, [the same longer test](raw/control.csv) gave 2.30× (2.03–2.38×).
Each trial executes 40 sweeps of 4,096 integers. Pilot files preserve
exploratory results only.

All 21 development workloads matched the original byte hashes in both
variants. Four extra controls also matched. Coverage counted 727 builds
for the 727 captured prompts and 384 builds for 128 tqdm updates. The
separate full-game sessions and digital rain executed zero BUILD_WEAVE
instructions. Their timing varies in both directions. The chart median
was 0.74× (0.59–1.41×) despite zero coverage. No ensemble-wide Pareto
claim follows from this run. The five holdouts were kept out of tuning.

Raw measure.py columns first/second mean ns per output/repeats for CPU,
batch calls/requested bytes for memory, traced peak/peak less returned
bytes for peak, and builds/field instructions for coverage. These are
separate passes. The monitored pass counts executions, not type-guard hits.
No measurement of compile-time overhead or savings on whole applications
is implied.

## Correctness

All three builds ran the same 1,213 CPython tests with 12 skipped per build
and no failures. Both modified builds passed 14 focused tests under the
debug allocator. The relaxed compiler and evaluator also passed these
under ASan and UBSan. Tests cover reference balance after 1,000 successes
and 1,000 exceptional reentrant calls, a lookup deleting the previous
operand's last external owner, exact subclass result identity, evaluation
order, Unicode widths, malformed specs, tracing, and source-free .pyc reload.
The direct differential loop covers 29,120 combinations. These checks
do not prove absence of all memory errors.
