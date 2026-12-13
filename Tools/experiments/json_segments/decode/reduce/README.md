# Weave input experiment 4 — sum of products during JSON decoding

This opt-in extension builds on [record projection](../project/README.md).
The two field names are supplied by the caller. Ordinary json.loads and
the previous projection interface remain available.

```python
from reduction import compile_sum_products

total = compile_sum_products("price", "quantity")
assert total('[{"quantity":3,"price":7},{"price":2,"quantity":5}]') == 31
```

The reference expression is
`sum(r[left] * r[right] for r in json.loads(text))` with default options.
The fast path accepts exact str documents containing a root array of
records. A scan keeps two signed integers, a presence mask and an
accumulator. The existing number scanner captures the magnitude after
establishing the token boundary. Only a direct integer with magnitude
at most INT64_MAX qualifies. Each matching occurrence updates its slot,
so the last duplicate wins. Equal field names can populate both slots.
Multiplication waits for the closing brace. Both multiplication and
addition use checked GCC/Clang builtins. The final Python integer is
returned through the JSON decoder, which also checks trailing data.

The fast path creates no per-record dictionaries, root list or Python
integers for the selected operands. The document memo still owns keys.
Unique and escaped keys, long discarded integers and constants can still
allocate. Auxiliary space depends on key diversity and nesting.

## Fallback

On a missing operand, unsupported row or value (including bool and float),
or overflow, the scanner abandons the reduction at a record boundary.
A private NotImplementedError signals the wrapper to restart projection
and run Python arithmetic after decoding completes. This preserves error
precedence even when an earlier row would raise KeyError and a later
row is malformed. INT64_MIN as an input also takes this path. A late
failure can cost nearly two scans. Non-array roots return a private
sentinel for ordinary evaluation. Bytes, subclasses and leading BOMs go
directly to the reference expression. The interface assumes standard
JSON defaults and supports no custom callbacks.

## Reproduction

Build the [projection experiment](../project/README.md) and prerequisites
first. Keep W set to that GIL CPython 3.16 executable. From here:

```sh
export WEAVE_MODE=indexed PYTHONHASHSEED=1
sh build.sh
sh check.sh
sh sanitize.sh
sh run.sh
```

[Times](times.csv) record 12 paired randomized rounds per CPU (1–5).
Column order gives the worker IDs in the order column. Separate persistent
processes run one at a time with process CPU timing. Reusable decoder
setup is excluded. All variants check result digests. Base uses the
original _json on the same interpreter, hybrid includes integer and key
recognition, project decodes selected fields before Python arithmetic,
and native uses this reduction. [Original](summary.csv) and
[projection](vs-project.csv) ratios are medians across CPUs of median
paired reference time divided by candidate time. Bounds are CPU extrema,
not confidence intervals. Allocation requests and bytes come from a
separate warmed call counting Python MEM and OBJ requests. They do not
measure peak live memory, RSS or energy.

## Backlog

- Cache the selection decision alongside each verified key, scoped to
  its projection. Exercise collisions, nested keys and changing selections.
- Infer the field set and eligible consumers in the compiler. Prove that
  intermediate objects cannot escape and preserve exceptions and effects.
  Retain ordinary execution when these conditions cannot be established.

## Findings

| Input | vs original | vs projection |
| --- | ---: | ---: |
| 256 records, 40 integer fields | 5.06× | 1.09× |
| 4,096 records, 40 integer fields | 6.05× | 1.14× |
| 4,096 records, two integer fields | 3.68× | 2.56× |
| Shuffled fields | 4.38× | 1.13× |
| Unused floats with integer operands | 9.83× | 1.13× |
| Unused escaped strings | 7.59× | 1.15× |
| Selected float (fallback) | 4.29× | 1.15× |
| Final product overflow (fallback) | 2.35× | 0.54× |

The 256-record calculation used 51 requests and 11,103 requested bytes
versus 423 and 57,265 with projection or 30,677 and 1,523,835 with base.
Repeating those records 16 times left the native counts unchanged while
projection grew to 8,127 requests and base to 493,106. The thin 4,096-row
case used 11 requests. Escaped keys still cost 9,741 on 256 rows.

The [initial trial](initial.csv) restarted with full decoding after
scanning the entire input when a guard failed. Selected float and late
overflow ran at 0.34× and 0.32× projection speed. With the early restart,
the selected float range spans parity (0.70–1.17×). Late overflow is a
consistent regression (0.52–0.74×). An integer accumulator that promotes
to Python integers on overflow could avoid rescanning this case.

Verification passed 4,231 reduction comparisons, the 4,451 projection
comparisons and the 1,812 key cases, also under ASan and UBSan on the
extension with leak checks disabled. The standard JSON suite ran 259
tests with one skip and no failures.
