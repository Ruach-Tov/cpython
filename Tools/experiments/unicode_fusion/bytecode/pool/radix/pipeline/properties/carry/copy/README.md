# Collecting ASCII membership while copying

Opt-in output-required kernels for the GIL Pipeline 3.16 experiment.
Use the earlier deferred plans if the output itself might be avoidable.
All cases here return the complete string and exact predicate results.

```python
from _properties import policy, fused, adaptive
html = policy("&<>\"'")
fields = ("a"*4096, "b")
plan = fused(" ", fields)
assert plan.rendered and html(plan)
assert adaptive(" ", fields, html) == (True, str(plan))
```

The [implementation](fuse.h) takes an exact separator and tuple, converts
fields to strings once in order and sizes the destination with overflow
checks. It handles separators, widening, singleton joins, embedded NULs
and non-ASCII bytes. Completed plans keep only the result and metadata.
The mask describes actual ASCII membership, so the digit output 1.25
excludes e even though the earlier conservative float alphabet included it.
This does not imply arbitrary context-sensitive escaping is safe.

## Strategies

* direct uses eager join and the earlier scalar policy checker.
* simd uses eager join and a new one-policy scan. On AVX-512 VBMI/BW
  each 64-byte input block indexes the 128-byte rejection table, masking
  Latin-1 bytes with their high bit set. It can stop on the first match.
* carry uses prior deferred plans with a check on realized text if needed.
* scalar collects 128 bits during a portable copy. fused uses AVX-512F
  variable shifts on eight bytes per step in long one-byte pieces. Counts
  outside 0 to 63 yield zero bits. Two independent accumulators cover
  ASCII. separate runs the same classifier after an ordinary join.
* single in the main sweep uses one_policy. It copies and checks a known
  policy together, accumulating flags across vector blocks. On a match
  in the first block of a long piece it bulk copies the rest. Short
  fragments use the scalar alphabet. No Plan allocation is required.
* single in the adapt sweep uses adaptive. It selects one_policy only
  with vector lookup support, two or three one-byte fields and a run of
  at least 2048 bytes in the fields or separator. Otherwise it calls the
  ordinary join and checks its result. The pilot threshold of 1024 bytes
  and up to eight fields regressed on the eight-field test. Thresholds
  are hypotheses tuned here, not independently validated defaults.

## Protocol

The [main harness](bench.py) and [adaptive follow-up](dispatch.py) time
construction through consumption on ready tuples. Process CPU time,
randomized method order per round, ten rounds per CPU on CPUs 1 to 5.
The second sweep reverses CPU order and changes the random seed.
Ratios above one favor the strategy. Summaries give the median of five
CPU medians of paired ratios and their range, not confidence intervals.
Raw times are ns per call. Allocation request counts and cumulative
bytes come from a separate warmed 100-operation batch. Python dispatch
and result construction are included. The one-policy producer returns
its pair in C while direct and simd use two Python calls. For narrow
comparisons of just the full-alphabet kernels use separate vs fused.
The separate classifier runs on one contiguous result rather than
individual fields, so vector eligibility and tail lengths can differ.

Run from properties with W pointing at Pipeline and PYTHONPATH containing
the experiment dependencies including _requests, tabulate, MarkupSafe and Rich.

```bash
bash build.sh
export PYTHONPATH="$PWD:$PWD/carry:$PWD/carry/copy:$PWD/policies:$PYTHONPATH"
"$W" -X dev -m unittest test_properties test_padding test_policy test_carry test_copy
cd carry/copy
bash adapt.sh
bash run.sh
```

For scalar-only validation add -DWEAVE_PORTABLE to the extension build.
Both native and forced portable extension builds were also tested with
AddressSanitizer and UBSan. The interpreter itself was not instrumented.

## Findings on this AVX-512 VM

| Strategy relative to baseline | Case | Sweep 0 | Sweep 1 |
| --- | --- | ---: | ---: |
| Full fused vs earlier carried proof | 4096, one check | 4.87 | 5.01 |
| Full fused vs separate full SIMD classifier | 4096, one check | 1.02 | 0.91 |
| Full fused vs SIMD scan | 4096, one check | 0.41 | 0.40 |
| Full fused vs SIMD scans | 4096, eight checks | 1.11 | 1.23 |
| Full fused vs SIMD scans | 65536, eight checks | 1.57 | 1.61 |
| Adaptive vs SIMD scan | 4096, one check | 1.29 | 1.31 |
| Adaptive vs SIMD scan | 65536, one check | 1.60 | 1.62 |
| Adaptive vs SIMD scan | 256 short fields | 1.01 | 1.00 |
| Adaptive vs SIMD scan | forbidden prefix | 0.86 | 0.92 |

The clean 4096 case joins 4096 a characters, a space and b.
With one check the adaptive path and SIMD scan each requested 4139
bytes in one allocation. The full plan added one 64-byte request.
These are kernel measurements on a shared VM. In particular the 4096
full-mask comparison to the same classifier in a separate pass crosses
parity. Much of its gain over the earlier plan is vectorization. The
adaptive path helps on long clean runs, but a short dirty prefix can
let an ordinary scan finish before fusion pays. No interpreter defaults
were changed. Fragment count, widening, and CPU features all matter.
