# Weave input experiment 5 — infer JSON consumers and cache field decisions

[app.py](app.py) is ordinary Python. No annotations, decoder API changes
or edits are required in the application. This is an opt-in extension and
import hook on the experimental GIL build. It does not change the default
interpreter or optimize arbitrary uses of json.loads.

## Try it

Build the [reduction experiment](../reduce/README.md) and prerequisites
first. Keep W set to that CPython 3.16 executable. From this directory:

```sh
export WEAVE_MODE=indexed PYTHONHASHSEED=1
sh build.sh
sh check.sh
sh sanitize.sh
sh run.sh
export PYTHONPATH="$PWD/cached:$PWD:$PWD/../project:$PWD/../reduce"
demo=$(mktemp -d)
cp app.py "$demo/records.py"
"$W" - "$demo" <<'PY'
import sys, json, infer_json
sys.path.insert(0, sys.argv[1])
infer_json.enable(sys.argv[1])
import records
payload = json.dumps([dict(price=7, quantity=3, unused="extra")]*256)
print(records.total(payload), infer_json.bind_sum.cache_info())
PY
```

## Compile-time inference

The [loader](infer_json.py) adapts Weave's checked-hash import design
for trusted source directories. It uses a separate weavejson2co cache
per optimization level and excludes its own directory. Cold compilation
identifies one-argument module functions that consume json.loads(doc)
directly or through one single-use local. Constant field names become
plan operands in bytecode. The original statements remain available.
Warm imports validate the source hash and reuse the compiled code.
Two bounded runtime caches bind plans to the experimental scanners.

- An immediate sum of a generator multiplying two literal field reads
  can become a checked [native reduction](../reduce/README.md).
- Other supported sums and list comprehensions project the required
  fields. Their Python expressions still run. Supported reads include
  tuples and combinations using addition, subtraction and multiplication.
- Whole rows, unknown calls, dynamic keys, filters, multiple loops, custom
  decoder arguments and extra statements decline the transformation.
- Runtime guards check an exact str with an array prefix, standard
  bindings and decoder state, and tracing/profiling. Inputs below 1,024
  code points use the original expression. This threshold is heuristic.
  The reduction inherits the projection restart on late overflow.

Use the matching extension with stock JSON and builtin bindings before
installing the hook. This research prototype assumes trusted modules
and stable runtime internals. It adds a private module global and uses
frame inspection. Debugger events, audit hooks, traceback shape, unusual
monkey-patching and concurrent changes during execution are outside
the equivalence tests. Inference does not analyze arbitrary control flow.

## Selection cache

[decision.patch](decision.patch) extends the hybrid scanner. Two parallel
byte arrays cost 320 bytes per allocated table. A full span and closing
quote match authorizes reuse of the action. A hash hit transfers both
the candidate and its action into the positional predictor. Actions
encode skip, keep and the selected arithmetic operand slots. Each scan
starts fresh. Nested objects can learn spellings without learning the
top-level selection. An unknown action is recomputed on demand.

## Paired measurements

| Consumer | Compiled vs original | Compiled vs ordinary on patched build | Explicit cached vs previous explicit |
| --- | ---: | ---: | ---: |
| Sum of products, 256 × 40 | 6.99× | 2.95× | 1.32× |
| List of pairs, 256 × 40 | 5.95× | 3.01× | 1.34× |
| Sum of prices, 256 × 40 | 6.22× | 3.41× | 1.15× |
| Two fields, 4,096 rows | 6.63× | 4.02× | 1.77× |
| Shuffled | 5.23× | 2.68× | 1.30× |
| Unique extra keys | 1.55× | 1.49× | 0.81× |
| Single tiny record | 0.90× | 1.01× | 1.02× |

For the first row the compiled consumer used 52 Python MEM/OBJ allocator
requests totaling 11,655 bytes versus 30,677 and 1,523,835 for original.
The explicit cached version used 51 and 11,423. This measures cumulative
requests in warmed calls, not live memory, energy or peak RSS.

The [pilot](pilot.csv) used padded actions in each candidate and no
size bypass. Tiny input reached only 0.61× ordinary patched performance.
In the final build it still lags original (CPU range 0.59–0.99×).
For unique extra keys the explicit cache range spans parity (0.73–1.24×).
The whole-row control received no compiler rewrite (0.96× ordinary
patched, range 0.85–1.14×). No application-wide speedup is implied.

[Raw rounds](times.csv) use five persistent workers in timing column
order, one active at a time, randomized for 12 paired rounds on each
of five CPUs. All check result digests. Setup and compilation are excluded.
Base uses the original extension, plain the new extension with ordinary
Python, previous and cached the two explicit APIs, and auto the import
compiler on the new extension. Ratios are medians across CPUs of per-CPU
median paired process CPU time ratios. Bounds are CPU extrema, not
confidence intervals. See [base](summary.csv), [plain](vs-plain.csv)
and [previous](vs-previous.csv) comparisons.

The 648 new comparisons cover unchanged source and collisions, including
changing projections, escapes and nested fields. Other checks exercise
cold imports, warm loads, source invalidation, rejected shapes and
rebound globals. The earlier 4,231 reduction, 4,451 projection and 1,812
key cases passed. All four scripts also passed with extension ASan and
UBSan (leak detection off). Standard JSON tests ran 259 with one skip.
