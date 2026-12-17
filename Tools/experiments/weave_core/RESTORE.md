# What did the three milliseconds buy?

The previous [persistence trial](PERSISTENCE.md) measured a complete
first batch after imports. On the 1,024-row weighted residual, the median
was 3.088 ms. In this paired rerun the original code took 3.012 ms.
Opening the store and reading the plan accounted for about a sixth.

| Phase, residual (µs) | c39e209 | Revised |
|---|---:|---:|
| Session setup excluding store open | 1,796 | 854 |
| Directory check, SQLite open, schema and lookup | 526 | 475 |
| Candidate parsing, independent proof and binding | 305 | 234 |
| Sampling, dispatch and result list | 292 | 323 |
| Close and context exit | 36 | 36 |

Medians of individual components need not sum to the median of totals.
The setup includes hashing an empty module, forming the key, compiling
the source expression and lazy imports. A cProfile run showed that an
additional generated copy of numeric_plan.py loaded to select the graph
extension. Both builds generate the same Python evaluator. The graph plan
now inherits the existing reference and continuation methods and binds the
graph extension once. This changes the internal class of a shared plan.

The proof now consumes the compiled source and candidate directly. It still
reconstructs and compares both polynomials, checks bounds and zero signs,
and binds the same per-row guards. Database hits request only forecast and
candidate. Schema creation waits until a missing table is encountered.
Foreign key enforcement is enabled on the write path. A [trace test](check_restore.py)
checks two compilations and one SELECT with no writes across two batches.

## Fresh interpreter measurements

| Case | Prior cache (ms) | Revised cache (ms) | Revised ordinary (ms) | Paired prior / revised (range) |
|---|---:|---:|---:|---:|
| Residual 1,024 | 3.012 | 1.919 | 1.860 | 1.54× (1.29–1.73) |
| Cubic 1,024 | 2.633 | 1.658 | 0.774 | 1.57× (0.65–2.31) |
| Cubic 262,144 | 56.229 | 54.662 | 58.233 | 1.02× (0.67–1.54) |

[Raw ns](restore.csv) from [12 rotating triples](bench_restore.py) on one
pinned CPU with matching hash seeds. Each process uses an existing learned
database or runs the revised ordinary tier selector. Timers include lazy
imports and list realization, exclude interpreter startup, explicit imports,
fixture generation and output comparison. Cache modes include phase timers.
Ordinary only measures total time. Long batches reuse the cubic fixture.
The revised cache beat the prior cache in 12, 10 and 7 of 12 trials.
Against revised ordinary it won 4, 0 and 9. Keep persistence opt-in.
Ranges describe the paired observations. No reliable large-batch gain
can be inferred here.

## Storage control

The experimental interpreter lacks dbm.ndbm. A separate [host Python
3.12 test](bench_store.py) used its Berkeley DB-backed ndbm interface
and SQLite WITHOUT ROWID. Both fetch the same expression by SHA-256 hex
key, then close. These are separate read-only workloads on populated
temporary databases with a warm filesystem cache. They exclude the join,
proof and concurrent update semantics of the live store.

| Median µs | SQLite, 1 key | Berkeley, 1 key | SQLite, 10,000 | Berkeley, 10,000 |
|---|---:|---:|---:|---:|
| Reopen in running process | 72 | 36 | 67 | 34 |
| Fresh process after backend import | 409 | 218 | 423 | 217 |
| Fresh including backend import | 1,564 | 2,609 | 1,533 | 2,460 |

[Raw results](store.csv) cover 100 alternating warm pairs per size and 12
fresh pairs per size. Including the Python binding import reverses the
ranking here. The comparison covers point lookups only.
The production choice would also have to cover atomic evidence updates,
locking and crash recovery. We retain SQLite in this experiment.

## Reproduction

After the [graph](GRAPH.md) and [operand](OPERANDS.md) builds, run from
Tools/experiments/weave_core on the GIL build. Use a separate host Python
with Berkeley DB for the last command.

```bash
old=$(mktemp -d)
for f in expression_graph.py persistent_plan.py numeric_prover.py; do
    git show "c39e209:Tools/experiments/weave_core/$f" > "$old/$f"
done
"$W" verify_graph.py
"$W" check_tiers.py
"$W" check_tier_streams.py
"$W" check_egraph.py
"$W" verify_numeric_prover.py
"$W" check_restore.py
"$W" check_persistence.py
"$W" stream_persistence.py
"$W" bench_restore.py "$old" > local-restore.csv
python bench_store.py > local-store.csv
```
