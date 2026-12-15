# Reuse the numbers produced by validation

The previous [cost trial](COST.md) found that Horner saved 30 ns but its
guard added 145 ns. We profiled the cubic, then changed the guard to hand
the evaluator an array of normalized numbers in the same 16-byte format
as its stack. This is an opt-in experiment for exact polynomial plans
on a GIL build. Existing search selection and batch defaults are unchanged.

```python
from bounded_egraph import search
from numeric_prover import prove
from egraph_cases import fixtures

_, source, domains, rows, _ = next(fixtures(False))
report = search(source, domains)
choice = prove(source, report.candidates[0], domains)
run = choice.bind(burst="fused")
assert list(map(run, rows)) == list(map(choice.original, rows))
```

The explicit mode can run an already-native alternative when the proof is
safe and the candidate fits, even if the ordinary profitability rule keeps
the original. Inspect the candidate and amortize the binding across calls.

## Profile

[Initial samples](op-before.csv) showed both the integer guard and a full
decimal parse, as well as dictionary cloning and repeated lookup.
[First fused trial](op-first.csv) removed the second parse and copy. Dictionary
iteration and lookup were still prominent. The final version resolves a key's
slot as it reads each dictionary entry. The [same-build profile](operand-profile.csv)
compares identical Horner arithmetic on the same 512-row fixture.

| Sample location | Direct | Previous guard | Fused |
|---|---:|---:|---:|
| General decimal parser | 120 | 71 | 0 |
| Integer domain reader | 0 | 89 | 95 |
| Unicode dictionary lookup (unicodekeys_lookup_unicode) | 82 | 88 | 0 |
| Clone combined dictionary keys | 0 | 42 | 0 |
| Total samples across all locations | 1,000 | 995 | 1,000 |

Linux x86-64 ITIMER_PROF, one pinned thread, four CPU seconds per path,
GCC -O2 -g. These are sampled instruction locations including inlined
functions, not call counts. A zero alone cannot establish absence. The
[fused path](fused.h) has no general parse or dictionary copy on hits.

At bind time the compiler remaps LOAD slots to guard order. A 64-byte
table maps hashes to at most 16 operand slots. Matching always checks
identity or Unicode equality and resolves collisions by linear probing.
Input order is irrelevant. The reader preserves negative zero and removes
trailing decimal zeros. All fields must pass before candidate execution.
On a miss the original plan runs on the original row. This can duplicate
some validation work. The stack retains no borrowed Python values.

## Timings

Ranges below span three hash seeds. All ratios use paired timings, with a
median of three pinned CPU medians per seed. Each CPU rotates plan order
through every position. A timing includes six passes over 512 rows. These
are synthetic warm calls in Weave, excluding compilation and binding.

| Kernel | Fused ns/row | Speedup vs previous guard | Speedup vs direct original |
|---|---:|---:|---:|
| Cubic to Horner | 216–220 | 1.78–2.08× | 1.24–1.29× |
| Shuffled cubic keys | 207–213 | 1.91–2.00× | 1.27–1.42× |
| Taylor cubic | 151–165 | 1.77–1.86× | 1.22–1.27× |
| Mortgage | 237–244 | 1.80–1.90× | 1.26–1.29× |
| Bézier | 228–236 | 1.94–2.00× | 1.20–1.27× |
| Cubic guard miss | 326–363 | 1.12–1.17× | 0.76–0.80× |

Holding the cubic expression unchanged and fusing only its inputs took
227–247 ns. The direct original took 268–279 ns. Guarded Horner therefore
benefits from both input processing and arithmetic. On the three kernels
that avoid promotion, the fused guard improved on the previous guard by
1.89–2.26×. The much larger ratios against the original combine multiple
optimizations. The regression numerator lacked an eligible candidate for
the text sink and was excluded.

[Seed 1](operand1/times.csv) · [Seed 2](operand2/times.csv) · [Seed 3](operand3/times.csv)
Each directory includes paired raw times. The candidate column is an
unguarded benchmark control. The same column keeps original arithmetic.
The two_pass control validates keys before separate dictionary lookups.

## When does search pay?

[Fresh batch 1](operand1/batches.csv) · [Batch 2](operand2/batches.csv) · [Batch 3](operand3/batches.csv)

With fresh compilation, search, proof, binding and output lists, Horner
lost to direct original execution through 65,536 rows in all three runs.
At 131,072 and 262,144 rows results varied across runs. At 262,144 rows
Horner achieved 0.98–1.22× against the direct original and 0.89–1.01×
against simply fusing the original. The batch uses repeated references to
the same 512 rows, six permutations on one CPU, excluding imports. There
is no reliable crossover here. Reuse a compiled plan when possible.

## Reproduce

Follow the [adaptive build](ADAPTIVE.md#reproduce), then rebuild both
extensions. Run the profiler only in an isolated single-thread process.
Use new directories for timed outputs.

```bash
DEST=clean bash build_numeric_guard.sh
DEST=clean bash build_adaptive.sh
"$W" check_operands.py
cc -O2 -shared -fPIC ../json_segments/decode/multiformat/profile/sample.c -o operand_sample.so
DEST=prof_op EXTRA_FLAGS=-g bash build_adaptive.sh
PYTHONPATH="$PWD/prof_op:$PYTHONPATH" "$W" profile_operands.py direct guard fused
here=$PWD
for seed in 1 2 3; do
    mkdir -p "trial$seed"
    (cd "trial$seed" && export PYTHONHASHSEED=$seed &&
        "$W" "$here/bench_operands.py" >times.csv &&
        "$W" "$here/operand_batches.py" >batches.csv)
done
```

The [checks](check_operands.py) passed 44,032 shuffled-row comparisons
plus boundary, collision, signed-zero and fallback tests. These and the
adaptive comparisons also passed ASan and UBSan with leak detection off.
