# Weave input experiment 1 — integer recognition during JSON decoding

[integer.patch](integer.patch) targets Modules/_json.c at 1808cbbd7d
(blob 7d231a0aece16937df80b2494fcfcd162fb42416). This is an opt-in
decoder experiment. It leaves the installed interpreter and encoder alone.
The [build script](build.sh) copies the source twice and patches just the
candidate. Both C extensions use the same headers, compiler and -O2 options.

## Paths

Accumulate up to 19 decimal digits into uint64_t during the lexical
scan. Even 9999999999999999999 fits. Respect the leading zero rule.
Determine the final token type after validating fractional and exponent
syntax, including backtracking for raw_decode. Only the builtin int
converter with a magnitude <= INT64_MAX and at most 19 digits qualifies
for direct PyLong_FromInt64. This handles negative zero as integer zero.
Negative 2**63 and larger magnitudes go through decimal conversion.

For other integer tokens shorter than 64 characters including any sign,
copy the ASCII spelling into a bounded NUL-terminated local array in
a non-inlined helper. PyLong_FromString performs the arbitrary-precision
conversion. For longer tokens the old conversion path remains, including
the configured integer-string limit. Float conversion and custom hooks
still consume the original spelling. The output remains the ordinary
eager graph. No keys, values or blocks of input are retained by a plan.

## Reproduction

Set W to the absolute path of the CPython GIL Pipeline 3.16 build-tree
python. Run here on Linux with the experimental repository checkout,
a matching source tree and logical CPUs 1 through 5 available.

```bash
export WEAVE_MODE=indexed PYTHONHASHSEED=1
export PYTHONPATH="$PWD"
bash build.sh
bash check.sh
bash sanitize.sh
bash run.sh
```

[Tests](verify.py) exercise converter hooks, repeated keys, error offsets,
integer bounds, Unicode widths, backtracking, digit limits and exponent
syntax. Differential verification uses a deterministic 50,000 inputs with
three invocations each, comparing hashes of raw_decode results and offsets,
full decodes inside arrays and custom number hook results, or error details.
The sanitized extension uses GCC AddressSanitizer and UBSan with leak
detection disabled. The interpreter is not instrumented.

## Protocol

[Harness](bench.py) uses separate warmed workers pinned to the same
CPU and times one worker at a time. It checks accelerator paths and hashes
of workload results. Each sweep uses 12 paired process CPU time rounds
per CPU, alternating order. The repeat reverses CPU and initial worker
order. Ratios are base over candidate. Summaries report medians of five
CPU medians of paired ratios. Low and high are observed CPU extrema, not
confidence intervals. Times in ns are separately aggregated medians.
Counts and bytes are allocator requests in the Python MEM and OBJ domains
in separate warmed calls using [the existing counter](../../unicode_fusion/ensemble_alloc.c).
They include resizes and do not represent live memory, RSS or energy.
These are synthetic inputs on a shared VM. Controls gauge variability.

The 22 cases include numeric arrays of 10,000 elements, bytes, malformed
input after a valid prefix, nested lists, repeated and unique keys,
non-ASCII strings, and synthetic tool responses. The key controls use
40 distinct 12-character names repeated across 128 records with null
values, or 5120 unique names. Compare a predicted next key, several
candidate strings and a prefix trie on those controls before choosing a
recognizer. Include reordered records and escaped-equivalent spellings.

records40 and consume2 both decode 256 records of 40 integers. consume2
then sums price times quantity. All 10,240 values are materialized.
forward loads a tool response, edits status and calls ordinary json.dumps.
Both are baselines for future consumer fusion and validated span reuse.
Preserve validation, duplicate key behavior and hook ordering when
investigating either optimization.

## Outcomes

| Workload | First sweep | Repeat |
| --- | ---: | ---: |
| 10,000 zeros | 2.82x | 2.83x |
| Six-digit positive integers | 2.31x | 2.21x |
| INT64_MAX | 2.38x | 2.41x |
| Varied signed integers | 2.38x | 2.20x |
| Same varied input as bytes | 2.22x | 2.45x |
| 30-digit integers | 1.21x | 1.21x |
| 40-field records | 1.30x | 1.25x |
| Decode 40 and consume two | 1.34x | 1.25x |
| Tool response | 1.08x | 1.07x |
| Decode, edit and encode | 1.01x | 1.05x |

[Initial direct-only patch](first/integer.patch) regressed on 30 digits
(0.93x and 0.96x). The [inline buffer](stack/integer.patch) recovered
that case but GCC enlarged scan_once_unicode's stack reservation from
88 to 136 bytes on this build. Isolating the buffer restored 88 bytes.
The null control still measured 0.98x and 0.94x. Shared-prefix keys
measured 0.99x and 0.90x. Both CPU ranges cross parity in each sweep.
These controls do not invoke integer conversion. Treat small differences
as unresolved. The prototype is not a universal speedup.

Zeros dropped from 10051 to 51 allocator requests per document and
six-digit positives from 19953 to 9953. For the 40-field records the
difference is 10240 requests, matching the number of integers. The
key controls show no allocation change. See [first](summary-0.csv)
and [repeat](summary-1.csv) plus the paired time files. The first and
stack subdirectories preserve the earlier patches and measurements.
