# Weave input experiment 2 — recognizing repeated JSON keys

The parent integer scanner still made a string for each key before looking
it up in the document memo. Here the decoder can recognize a previously
validated spelling directly in the source. It takes a new reference to the
canonical key and resumes just past the closing quote. Values and result
containers still take their ordinary paths. These are opt-in extension
builds, leaving the interpreter and installed decoder unchanged.

## Contract

- One optional table per scanner call, shared down the recursion. It is
  allocated on the first nonempty object in inputs of at least 256 code
  points. A failed table allocation leaves the ordinary path available.
- Try the first 64 positions per object, learning keys up to 64 code
  points long. The original scanner must validate the first spelling.
  Equal source and decoded lengths prove there were no escapes since
  every JSON escape consumes more code points than it produces.
- The input owns each source span and the private memo keeps canonical
  keys alive until the scan returns. Comparisons stay within one input
  and one Unicode kind. Reentrant calls have separate tables.
- Every hit requires the entire raw key and closing quote. Trie traversal
  verifies each code point. Other paths check bounds and compare the
  original bytes. A mismatch, truncated input or escaped spelling goes
  through the parent scanner and memo, preserving diagnostics, duplicate
  keys, hooks and strictness. Nothing depends on object key order.

## Alternatives

| Build | Strategy |
| --- | --- |
| predict | Remember the last key at each field position. |
| few | Probe that position and the next three cyclically. |
| trie | Follow sparse sibling links in a bounded 512-node prefix trie. |
| hash | Locate the quote and sample length and both ends for a 256-slot table with four probes. |
| hybrid | Try the predicted span, then hash. Update the prediction on a hash hit. |
| adaptive | Skip recognition in newly entered objects after 128 consecutive misses. An active ancestor can still reset the counter. |

The hybrid costs 5,120 bytes per eligible scan on this 64-bit build.
The per-position predictor alone costs 1,024 bytes. Bucket collisions
can lose hits, including for keys with equal ends and different middles.

## Reproduction

Use the [parent build](../README.md) first, keeping W set to the same
3.16 executable. From this directory on Linux with CPUs 1–5 available:

```sh
export WEAVE_MODE=indexed PYTHONHASHSEED=1
sh build.sh
sh check.sh
sh sanitize.sh
sh run.sh
sh cutoff.sh
```

Each candidate passed test.test_json (259 run, one skipped). All matched
the integer scanner on 1,812 differential cases plus checks of identity,
duplicate ordering and reentrancy. The same differential checks passed
under ASan and UBSan on the extensions with leak detection disabled.

The [first sweep](summary.csv) compares five strategies to the integer
decoder (fused). The [second](cut-summary.csv) adds the cutoff and the
[original decoder comparison](base-summary.csv) uses the same second
sweep with a different reference. Base is the unpatched _json extension
from the parent build on the same experimental interpreter. See
[times](times.csv) and [cutoff times](cutoff.csv). Order digits index
the timing columns from zero. All workers verify output digests. For
each case, five pinned CPUs each run 12 randomized paired rounds in
separate persistent processes, one timed worker at a time. Ratios are
medians of CPU medians of paired process CPU times (reference divided
by candidate). Low and high are CPU extrema, not confidence limits.
Absolute times are summarized separately. Calls and cumulative requested
bytes cover Python MEM and OBJ allocations in separate warmed calls.
They do not measure live memory, RSS or energy.

## Findings

| Input | Hybrid / integer, first sweep | Hybrid / original, second sweep |
| --- | ---: | ---: |
| Shared prefixes, stable order | 2.46× | 2.29× |
| Distinct prefixes | 2.41× | 2.32× |
| Shuffled fields | 2.00× | 1.81× |
| 256 records × 40 numeric fields | 1.94× | 2.67× |
| Decode 40 and consume two | 1.90× | 2.55× |
| Tool response | 1.48× | 1.47× |
| Decode, edit and encode | 1.18× | 1.26× |
| Unique keys across rows | 0.90× | 0.88× |
| Escaped spellings | 0.95× | 0.91× |
| Null array | 1.08× | 0.88× |

On shared prefixes the trie reached 1.41× versus the integer decoder
despite eliminating the same duplicate key allocations as the hybrid.
The position predictor reached 2.50× but just 1.04× when shuffled.
Hash alone reached 2.12× shuffled. The hybrid retained most of both wins.

For 40 numeric fields the hybrid reduced allocator requests from 30,675
(original) to 10,236. The integer decoder alone used 20,435. The extra
10,199 saved match 255 × 40 repeated keys less one table. The consumer
still decodes all 40 fields. Projection is a separate experiment.

In sweep two the cutoff recovered unique rows (0.75× to 1.00× against
the integer decoder) and escaped spellings (0.91× to 1.00×). But four
unique rows before 128 repeating rows erased nearly the whole benefit
(2.29× to 1.01×). Try periodically sampling after misses. Investigate
the null control separately before enabling anything by default. It
never enters the object path and the observed differences cannot be
attributed to key matching alone.
