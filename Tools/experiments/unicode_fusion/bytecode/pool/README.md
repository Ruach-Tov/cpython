# Sharing Weave field programs

[pooled.patch](pooled.patch) applies after [relaxed.patch](../relaxed.patch).
It adds a compiler-owned dictionary keyed by the exact literal spec, with
None standing for an omitted spec. The compiler parses each supported
spelling once during a compilation, including nested functions. The dictionary
dies with the compiler. Only emitted constants remain in the code objects.

For the two-field Cave prompt, the new disassembly omitting RESUME and
RETURN_VALUE is

```text
LOAD_FAST_BORROW  0 (t)
WEAVE_FIELD       0 (('03d', 3))
LOAD_FAST_BORROW  1 (r)
WEAVE_FIELD       0 (('03d', 3))
BUILD_WEAVE      17 (('[turn ', ('03d', 3), ' | room ', ('03d', 3), '] >>> '))
```

Both fields and both references in the plan use the same immutable tuple.
The two entries are fallback spelling and minimum sign-inclusive decimal
width. This is a parsed descriptor for a shared C renderer. There is no
per-spec native code generation. CPython's recursive constant merging can
share the descriptor across functions compiled together. Each function
still uses its own local co_consts indices. Repeated entire plans share
a constant too. Separate compile calls have independent caches.

The exact compact integer path keeps the temporary strong reference, and
only reads the width in the final build. Every other value still reaches
its own field guard in source order. A custom __format__ can distinguish
03d from 003d, mutate a later name, raise, or produce a different value
each time. Sharing stops at the program. No user result is memoized.

The low four bits of BUILD_WEAVE encode the field count minus one, so the
stack effect is available without a code object. The remaining bits index
the plan. Thus 17 selects plan 1 with two fields. Plan indices from 16
require EXTENDED_ARG. Constant compaction remaps only the index bits.
Both instructions reference constants but neither is a literal load for
the flow graph optimizer. dis displays the unpacked plan as argval.

| Prompt | Stock | Temporary reference | Pooled |
| --- | ---: | ---: | ---: |
| Bytecode bytes | 26 | 22 | 16 |
| Maximum stack slots | 5 | 3 | 2 |
| Explicit LOAD_CONST instructions | 5 | 3 | 0 |

### Parser probe

For a separate diagnostic executable, insert this line at the start of
weave_width in Python/codegen.c and rebuild. Leave it out of timed builds.

```c
fprintf(stderr, "parse %s\n", PyUnicode_AsUTF8(s));
```

Run the following with -I -B -S.

```python
import marshal
src = "def f(x): return f'{x:03d}{x:03d}{x:003d}'\ndef g(x): return f'{x:03d}'"
co = compile(src, '<probe>', 'exec')
ns = {}
exec(marshal.loads(marshal.dumps(co)), ns)
for i in range(1000):
    ns['f'](i)
    ns['g'](i)
compile(src, '<probe>', 'exec')
```

Each compilation printed one line for 03d and one for 003d. Loading and
running the code printed none. The normal tests also check identity after
marshal, full source-free .pyc reload, callback order, references, all 16
arities, and constant compaction with large operands.

### Validation

The pooled interpreter passed 19 focused tests under the debug allocator.
The same 12 CPython test modules used in the previous experiment ran 1,213
tests with 12 skipped and no failures. The three patches applied in order
to the baseline reproduced all nine modified source files byte for byte.

### Results

The [Unicode prompt comparison](raw/retention-summary.csv) ran 727 prepared
pairs in randomized order across three warm interpreters. The prompt
returned a str without encoding. Five pinned CPUs each ran 15 paired rounds.
Speedups are medians of per-CPU median paired ratios. Ranges are extrema
of those five medians, not confidence intervals. Independent median times
need not divide to the paired ratios.

| First operand starts at | Stock ns | Relaxed ns | Pooled ns | Stock / pooled | Relaxed / pooled |
| --- | ---: | ---: | ---: | ---: | ---: |
| 0 | 440.6 | 101.9 | 90.8 | 4.38× (4.02–4.49) | 1.11× (0.95–1.19) |
| 1,000,000 | 428.9 | 104.6 | 100.1 | 3.89× (3.09–4.73) | 1.08× (0.96–1.23) |

The two Weave builds both requested 752 allocations and 94,501 bytes for
the first batch, versus 3,570 and 217,756 for stock. Pooling removed
dispatches and stack traffic but showed no further allocation savings here.

[scale.py](scale.py) compiles a lambda with adjacent fields using either
03d throughout or successive widths starting at 3. It times 100 complete
compilations and 10,000 calls per sample, one warmup and nine measured
rounds per CPU. Each call renders the same integer in every field. Width
affects output length, so compare builds within a row. The programs column
counts distinct WEAVE_FIELD operands. The old no-argument opcode has one
distinct operand, None. Only the pooled build has actual program indices.

| Fields | Relaxed / pooled render | Relaxed / pooled compile |
| --- | ---: | ---: |
| 2 repeated | 1.04× (0.96–1.08) | 0.95× (0.86–1.15) |
| 8 repeated | 1.06× (1.03–1.19) | 0.96× (0.78–1.25) |
| 16 repeated | 1.18× (1.14–1.33) | 0.92× (0.72–1.07) |
| 16 distinct | 1.04× (0.94–1.21) | 0.73× (0.61–0.99) |

The clearest render improvement was at 16 repeated fields. Bytecode
shrank from 106 to 72 bytes and the marshalled lambda code object from
398 to 326 bytes. Compilation itself did not show a reliable speedup.
With 16 distinct specs the paired ratio corresponds to roughly 37% more
compile time. The new dictionary, program tuples and recursive constant
handling all add work. This experiment combines pooling and eliminating
constant loads, so it cannot attribute the results to either alone.
See [all sizes](raw/scale-summary.csv).

All 21 development hashes and four extra controls matched. With encoding,
the [paired prompt](raw/focused.csv) measured 1.09× (0.86–1.27) versus
relaxed. The bracketed padded integer measured 1.09× (1.07–1.22).
The [full suite](raw/summary.csv) was noisy even on workloads executing
zero Weave instructions. The two full Cave sessions had zero coverage.
No whole-application speedup follows from the prompt results.

### Reproduction

Follow [BUILD.md](../BUILD.md) for the stock and relaxed builds and the
ensemble dependencies. In a fresh fourth tree at weave-baseline-v1 apply
weave.patch, relaxed.patch and pool/pooled.patch in order before regeneration
and compilation. Keep caches separate. The pooled build uses private magic
53710. Run from the lab checkout with absolute paths and the same PYTHONPATH
as the parent benchmark.

```sh
out="$work/pool-results"
export CONTROL="$work/relaxed/python" TRIAL="$work/pooled/python"
PYTHONMALLOC=debug "$TRIAL" -X dev -B "$lab/pool/test_pool.py"
bash "$lab/run.sh" "$out"
python3 "$lab/pool/scale.py" "$work/fork/python" "$CONTROL" "$TRIAL" >"$out/scale.csv"
python3 "$lab/pool/scale.py" "$out/scale.csv" >"$out/scale-summary.csv"
export CONTROL="$work/fork/python" TRIAL="$work/relaxed/python" RELAXED="$work/pooled/python"
export CACHES="$work/prompt-caches"
python3 "$lab/retention.py" >"$out/retention.csv"
python3 "$lab/retention.py" "$out/retention.csv" >"$out/retention-summary.csv"
```

In the reused run.sh files, fork means relaxed and trial means pooled.
In retention.csv the historical labels CONTROL, TRIAL and RELAXED stand
for stock, relaxed and pooled respectively. The vs_guard column compares
to relaxed in this run. The scale files name the builds directly.
