# Weave XML — selective attribute realization

Weave passes the consumer's required attribute names to the parser once
per document. A child-text reduction requests no attributes. The existing
frontend and row program require no changes. This opt-in build extends the
[depth-only experiment](../depth/README.md) using copies of its sources.

## Reproduction

Build the depth-only experiment and its prerequisites first. From this
directory, keep W set to the same GIL CPython 3.16 executable and run

```sh
sh build.sh
sh check.sh
sh run.sh
sh application.sh
DEST=full EXTRA_FLAGS=-DWEAVE_EXHAUSTIVE sh build.sh
sh order.sh
PYTHONPATH="$PWD/opt:$PWD:$PWD/../shared:$PWD/.." "$W" - <<'PY'
import weave
total = weave.bind(weave.compile_sum(), 'xml_attributes', 'price', 'quantity')
print(total('<data><row price="7" comment="unused" quantity="6"/></data>'))
PY
```

The generated weave.py and opt directory must precede their parent
counterparts on the module path. The optional full build disables only
the early exit for the order comparison.

## What the parser does

[attributes.patch](attributes.patch) adds a private per-parser selector.
The parser holds a strong reference to a tuple of exact strings. Without
a selector, normal start events still receive every attribute. An empty
tuple skips the attribute loop. A nonempty selection compares Expat's
UTF-8 name to each requested key before materializing a Python value or
building a name-cache lookup key. Namespaced URI}local is compared with
ElementTree's {URI}local. The matching selector string itself can be
used as a dictionary key. Source order is preserved.

The parser stops comparing once all requested names are present.
Duplicate requests are harmless but can prevent early exit. Expat checks
the complete start tag first, including duplicate expanded names and
malformed values. The optimization saves downstream Python work. It
does not eliminate Expat's tokenization, validation or entity handling.
The filter is parser-wide, not path-specific. Same-named attributes on
unrelated elements can still be realized. Every delivered start event
still gets a dictionary. The linear lookup favors small selections.

Each parser owns its demand independently. Registration validates the
whole tuple before replacing the old selection. Invalid Unicode selectors
fall back to ordinary name lookup through the Weave binding. Stock
ElementTree, which lacks the private method, retains its ordinary behavior.

## Measurement design

[First sweep](summary-31.csv) and [repeat](summary-79.csv) use synthetic
in-memory documents, 16 paired rounds per CPU, two parses per timing, and
randomized order on CPUs 1–5. All paths verify the same arithmetic result.
Tree builds a full tree, depth uses the previous FASTCALL and depth-only
binding, and selected adds the new filter. All three use the same patched
parser to isolate the change. Two-field inputs use 2,048 rows, other
widths 256. See [first rounds](times-31.csv) and [repeat rounds](times-79.csv).

The [application benchmark](program-summary.csv) instead uses the stock
installed parser and ordinary source against the guarded compiler with
the new extensions. It includes runtime dispatch but excludes compilation
and plan binding. [Application pairs](program-times.csv) and the
[order experiment](order-times.csv) use separate persistent workers and
12 alternating paired rounds per CPU. Reported speedups are medians of
CPU medians of paired process CPU time ratios. Low and high are CPU
extrema, not confidence intervals. Absolute times are aggregated separately.
Allocation figures are warmed MEM/OBJ requests and cumulative bytes,
not peak memory, RSS or energy.

[Order controls](order-summary.csv) hold the same two values, record
count (512) and keys constant, changing only attribute placement and the
early-exit build switch. With both keys first among 80, stopping early
gave 1.18× (1.01–1.23×). With both last it gave 1.01× (0.74–1.06×).
At 40 fields with keys first, 1.17× had a range crossing parity.

## Results

| Workload | Filter vs depth, first / repeat | Compiled application vs stock |
| --- | ---: | ---: |
| 40 attributes, required pair first | 2.01× / 1.92× | 2.23× |
| Two attributes | 1.09× / 1.27× | 1.71× |
| 40 child elements, no attributes | 1.04× / 1.03× | 1.35× |
| Two child elements, no attributes | — | 1.62× |
| 38 unwanted attributes with two child elements | 1.61× / 1.79× | — |
| 40 attributes, required pair last, constant payload | 1.54× / 1.49× | — |

For 40 attributes the compiled application ratio ranged from 1.86× to
2.59×. Requests fell from 22,056 to 625 and bytes from 1,242,414 to
36,853. The isolated depth-only comparison went from 21,349 requests
to 625. With no attributes, the incremental effect on 40 children was
unresolved in both sweeps. The last-position control uses different
payloads from the first-position application. Use the order experiment
for the controlled early-exit comparison.

The selector passed 1,046 attribute comparisons including namespaces,
defaulted attributes, multiple encodings, malformed input and duplicate
expanded names. Additional checks cover independent parsers, changing
selectors and invalid registrations. The depth checks, 7,056 multiformat
cases and frontend checks also passed. These scripts passed again with
ASan and UBSan on the extensions, leak checks disabled. The standard
ElementTree suites ran 544 tests with 13 skips.
