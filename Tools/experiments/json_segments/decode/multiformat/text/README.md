# Weave XML — selective character data

An opt-in experiment on top of [attribute selection](../attributes/README.md).
The existing XML row program and ordinary Python examples are unchanged.
The new binding communicates a target-specific demand for text when the
parser is created.

## Producer and consumer

Expat continues to validate XML, expand character references and supply
UTF-8 character data. Its callbacks may split a number at any position.
Before ElementTree creates a Unicode object, the patched parser asks the
native Weave target to consume that span. There are three modes.

- **Prior** uses the earlier depth and attribute optimizations and delivers
  all text as Python strings.
- **Skip** suppresses text when neither operand is pending or the target
  already needs fallback. Selected text still follows the Unicode path.
- **Direct** also accumulates selected ASCII digits and a leading sign
  directly from each Expat span. The target keeps the magnitude, digit
  count and sign across callbacks. No borrowed character pointer survives.

The target already tracks pending operands, first matching children and
depth. No extra path lookup is required. In attribute-only reductions
there are no pending text operands. Ordinary targets retain their regular
data callbacks. An explicit opt-in requires the matching versioned capsule,
the exact native target type and a boolean mode. The descriptor and type
in [text_sink.h](text_sink.h) have static lifetime in the extension.
This is a private interface between matched experimental modules.

The decimal path accepts at most 18 digits as in the previous target.
Mixed content, whitespace, unsupported integer spellings or overflow may
require restarting with the tree and Python arithmetic. An unsupported
operand only marks the speculative result unusable. The parser continues
checking the rest of the document so syntax errors take precedence.
The fallback distinguishes a missing child (None) from an empty child
(empty string), matching findtext. The binding also works with a parser
that lacks the new method.

The input remains an in-memory document. This removes downstream work
on Expat's output, not the cost of parsing the original XML. The parser
still delivers start and end events and resolves opening names.

## Reproducing

Build the preceding attribute experiment first, including its prerequisites.
Keep W set to the GIL CPython 3.16 Pipeline executable. From here run

```sh
sh build.sh
sh check.sh
sh run.sh
sh application.sh
PYTHONPATH="$PWD/opt:$PWD:$PWD/../shared:$PWD/.." "$W" - <<'PY'
import weave
total = weave.bind(weave.compile_sum(), 'xml_children', 'price', 'quantity')
print(total('<r><row><price>-&#49;2</price><notes>unused</notes><quantity>3</quantity></row></r>'))
PY
```

The example should print -36. The [patch](text.patch) applies to local
copies so the preceding builds remain reproducible. Place opt and this
directory before the parent paths when importing the generated modules.

## Measurement protocol

The [first sweep](summary-31.csv) and [repeat](summary-79.csv) use the
same patched parser and target for all four paths including a full-tree
control. Each CPU runs 16 paired rounds of randomized order with two
parses per timing. The harness checks all results. See the [first raw
rounds](times-31.csv) and [second raw rounds](times-79.csv).

The [application results](program-summary.csv) compare stock ElementTree
and ordinary Python source with the guarded Weave frontend and patched
extensions. Two persistent processes alternate first position for 12
paired rounds on each CPU. [Application pairs](program-times.csv) include
dispatch but exclude input generation, compilation and binding.

All workloads are synthetic. Ratios are medians across CPUs 1–5 of
median paired reference/candidate process CPU time ratios. Low and high
are CPU extrema, not confidence intervals. Absolute timings are aggregated
separately. A separate warmed call measures cumulative Python MEM/OBJ
allocator requests, not peak memory, RSS or energy.

## Results

| Input | Direct vs prior, first / repeat | Prior requests | Skip requests | Direct requests |
| --- | ---: | ---: | ---: | ---: |
| 256 records × 40 children | 1.16× / 1.13× | 20,583 | 10,910 | 10,631 |
| 2,048 records × 2 children | 1.13× / 1.05× | 8,433 | 8,433 | 6,199 |
| 512 records with unused emoji text | 1.50× / 1.38× | 4,665 | 3,129 | 2,105 |
| 256 records × 40 attributes | 0.98× / 0.98× | 625 | 625 | 625 |

For 40 children the CPU ranges against prior were 1.08–1.28× and
1.01–1.43×. Skipping unused text accounted for 9,673 of 9,952 removed
requests. Against skip alone direct parsing measured 1.08× and 1.11×,
with the first range crossing parity. Narrow records contain no unused
text. Their timing ranges include parity. The split-digit timings varied
between sweeps (1.27× and 0.98× vs prior). The wide-attribute control
has no text callbacks and no resolved speed difference.

For unused emoji text requested bytes fell from 1,789,669 to 89,829.
The matched control uses 128 emoji characters per unused field. It is
a specific stress case, not a prediction for arbitrary XML.

For the unchanged wide child application the compiled path measured
1.58× stock (1.26–1.97×), with 396,741 requested bytes vs 1,882,913.
The stock comparison includes earlier Weave optimizations.

## Checks

[Text checks](verify_text.py) include 3,388 comparisons covering input
splits, UTF-8 and UTF-16, CDATA, references, mode switches, fallback,
namespaces and malformed documents. Empty and missing elements are
tested independently. Prior depth checks, 1,046 attribute comparisons,
7,056 multiformat comparisons and frontend tests are also run.
All of these checks passed normally and with extension ASan and UBSan
(leak detection disabled). The standard ElementTree suites ran 544
tests with 13 skips and no failures.
