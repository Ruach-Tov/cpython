# Reuse JSON record structure within a call

Experimental built-in GIL 3.16 trial against [scalar roots](../README.md)
at 55f5485. This changes no default build or application source.

The first list or tuple of at least four items starting with an exact
dict gets one attempt. Compile each key with its preceding brace or
separator and following key separator. Validate exact dictionaries by
size and key pointer identity in insertion order, retaining borrowed
values. At least four matching rows are required. After a mismatch,
keep the matching prefix and visit the remaining items normally.
The emitter consumes the plan once, including for aliased sequences.
The existing 16-bit program handles each value independently, including
nested arrays, escapes, nonfinite policy and Unicode widening.

The plan holds 2–32 fields, at most 512 bytes of prefixes and at most
8,192 pointer slots for the entire candidate. Only unescaped ASCII keys
are admitted. Pointer comparison invokes no equality hooks. The source
graph remains alive under the parent experiment's GIL and no-callback
constraints. Recursion and cycle checks still apply to each row. Failed
value planning discards the plan. No pointer survives the encoding call.

## Measurements

[Results](results.csv) use stock, compiler-only, previous built-in and
candidate workers in randomized rotating order. Two seeds × six pinned
CPUs × 12 rounds per case, process CPU time, with two additional 24-round
sweeps for seven cases. Output digests checked in each worker. The two
groups are reported separately. [Increment](increment.csv) pools all
rounds for each case then takes the median of six CPU median paired
previous/candidate ratios. Ranges describe variation across CPUs on one
shared machine. They are not confidence intervals. [Pairs](pairs.csv)
give ns per operation. The workloads are known regression cases.

| Case | Pooled vs previous | Main sweep vs stock |
|---|---:|---:|
| Starlette JSONResponse | 1.381× | 3.125× |
| Four records | 1.105× | 2.582× |
| 64 records | 1.654× | 3.783× |
| Last row reordered | 1.612× | 3.874× |
| Mixed value types | 1.564× | 4.113× |
| 32 columns | 2.042× | 3.427× |
| Non-ASCII values | 1.488× | 2.820× |
| anytree | 1.040× | 1.481× |
| jsonpickle | 0.985× | 1.101× |
| JSON Patch | 0.951× | 1.200× |
| Two records | 0.948× | 2.108× |
| Empty dict | 0.964× | 1.999× |
| Simple dict | 0.964× | 1.938× |

[Separate counters](counts.csv) confirm 32 rows and 160 fields for
Starlette, 63 rows for the late mismatch and zero for reordered second
rows or equal distinct keys. [SIGPROF](star.txt) puts _PyDict_Next at
152/1236 vs 77/1247 Starlette samples. Sampling shares are approximate.
Small controls warrant further work. Even empty dicts slowed down despite
never entering this plan, so code layout is a possible confounder.

[Traced peak bytes](memory.txt) include output, median of eleven warm
calls above baseline. Starlette stayed at 7,232 bytes, 64 rows grew
from 5,078 to 7,214 and 32 columns from 40,849 to 53,737. These are
tracemalloc measurements and exclude stack and untracked allocations.

## Reproduction

Build the parent first. In a fresh copy of this directory run
bash reproduce.sh with the parent's absolute TREE, FIELD, STOCK and LAZY
paths. The scripts stage C sources through [patch.py](patch.py).
The additional [12,115 checks](check.py) matched stock, including aliases,
cycles, callbacks, subclasses, order, unusual separators, width limits
and errors. The parent 201,343 checks and API checks also matched.
All three ran under UBSan on the combined encoder translation unit with
dev mode. Isolated startup and three subinterpreters passed. JSON, CSV
and tomllib ran 434 tests with five skipped and no failures. No
free-threaded, full-suite or energy test was performed.
