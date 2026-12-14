# Decision lambdas for independent reductions

An opt-in extension of [conditional demand](../conditional/README.md).
Each reduction can have its own Boolean condition. The compiler propagates
those conditions backward to the fields that each reduction uses.

```python
from unified import compile_plan

fields = {k: (k,) for k in ('price', 'quantity', 'sold', 'returned', 'available')}
totals = compile_plan(
    fields, 'price', 'price', 'quantity',
    where='lambda sold, returned, available: (sold, returned, available and not sold)',
)
print(totals.decide({'sold': False}))
assert totals.json()('[{"sold":false,"returned":true,"available":true,'
                     '"price":17,"quantity":4}]') == (0, 17, 4)
```

[Example](sales.py) and [implementation](decision.patch). Pass restricted
lambda **source**, a tuple of condition strings, or one condition for every
reduction. None means unconditional. Names, and, or and not are supported.
The compiler parses the syntax without calling user code. Arbitrary Python
functions are outside this experiment. The multi-output API is explicit.
The preceding guarded frontend remains available for its earlier subset.

## When can we decide?

A test has two continuations, chosen by the truth of a slot. Terminals 0
and 1 reject and accept a reduction. The compiler interns identical nodes
and stores one entry point per output. Arithmetic code is unchanged.
Each output has a precomputed operand mask and instruction range.

For up to five distinct predicate slots, the compiler tabulates the three
states of each input (unknown, false and true). Each complete assignment
yields a set of active outputs, the union of their operand masks and a
trace of reachable tests. Each partial assignment takes the union of
possible operands and the intersection of required operands across
completions. For three tests this takes 27 entries of 16 bytes each.
The cap is 243 entries or 3,888 bytes per program, excluding metadata.

`plan.decide(known)` calls the same native decision logic as the readers.
Use field paths or single-component names as keys, with Boolean or integer
values. It reports payloads required in every completion, conditional
payloads, outstanding predicates and zero-based enabled output indices.
Omitted payloads cannot affect any output under the current assumptions.
For JSON these decisions are provisional until the record closes.

If the two conditions are sold and not sold, and both use price, then
price is already required before sold arrives. Conversely, if a and b
controls a payload and b arrives false, the payload can be dropped.
We must still read a because Python evaluates it first and it may raise.
A row cannot commit with unresolved reachable tests.

Larger programs use the shared acyclic graph directly. This remains
conservative about correlations between unresolved tests. Decisions can
be later than with the table. Limits are 64 test nodes, 32 total slots,
16 sums, 255 path transitions and 256 arithmetic instruction words.

## Producer behavior

- JSON keeps validated short integer spans when demand is conditional or
  absent. A duplicate key can revoke a decision, including all predicates
  beneath a replaced object. Only still-required spans resume at row end.
- CSV uses resolved headers. It can defer uncertain cells and discard
  unnecessary ones. Its 16-row adaptive policy now monitors unused payloads
  even when another consumer is active.
- XML prunes newly unreachable fields and preserves first matches. It
  eagerly processes possible values that precede their flags, since Expat
  delivers transient fragments. Syntax validation continues in all readers.

## Measurements

[The benchmark](bench_decision.py) uses 500 records with eight numeric
fields and three independently sampled flags. The sales and returns
consumers share price and quantity. A third consumer runs when available
and not sold. A 10% flag probability yielded 142 rows contributing to at
least one sum. It does not mean exactly 10% of rows were accepted.

[Instrumented counts](counts.csv) show 475 payload slot writes instead of
4,000 with flags first on all three producers. With flags last, JSON and
CSV saved 4,000 spans and resumed 475. XML stored 4,000 operands. Even
when every flag was true, the third consumer was inactive and only 2,000
values were needed. These counters do not measure allocations or energy.

Each cell gives the two median throughput ratios against the same decision
program with eager collection (withdraw=False). Both skip inactive sums.

| Reader | 10% flags first | 10% flags last | 50% flags first |
| --- | ---: | ---: | ---: |
| JSON | 1.03 / 1.02 | 1.02 / 1.02 | 1.00 / 0.99 |
| CSV | 1.21 / 1.21 | 1.11 / 1.09 | 1.06 / 1.06 |
| XML | 0.91 / 0.89 | 0.92 / 1.03 | 1.01 / 0.94 |

With 10% flags first the initial graph evaluator gave CSV ratios of 0.97
and 0.97. Precomputation improved this comparison, although CPU ranges
crossed parity in both table sweeps. CSV with all flags true and last
still measured 0.94 and 0.90. XML and JSON gains were inconsistent.
Keep eager collection available.

Five pinned CPUs each ran 16 randomized paired rounds per case. Timings
are process CPU time per document, excluding generation and compilation.
The reports give the median of per-CPU median ratios and CPU extrema,
not confidence intervals. The Python column compares against a separate
single-parse library implementation in the same experimental interpreter.
The diagnostic API and lambda spelling were added after timing. Timings
use the equivalent tuple-of-strings spelling.

- Table [31](summary-31.csv) and [79](summary-79.csv), with raw rounds
  [31](times-31.csv) and [79](times-79.csv).
- Earlier graph [31](graph-31.csv) and [79](graph-79.csv), with raw rounds
  [31](graph-times-31.csv) and [79](graph-times-79.csv).

## Reproduce

Build the preceding conditional experiment and its prerequisites first.
Set W to the absolute GIL Pipeline executable. Use CPUs 1 through 5.

```sh
sh build.sh
. ./env.sh
"$W" sales.py
sh check.sh
sh counts.sh
sh run.sh
```

[Tests](verify_decision.py) include all 243 partial assignments of a
five-flag program compared with independent Python evaluation of every
completion, repeated JSON subtree replacement, ignored invalid operands,
the larger graph path, arithmetic replay and malformed programs. The
counter build changes the private output shape and is separate from timing.
