# Compiled XML demand automaton

This experiment uses the existing [native structural callbacks](../events/README.md).
It keeps the specialized two-field implementation available. Nothing changes
for ordinary imports. The new producer is XML only.

## Profile first

[Samples](samples.csv) cover the previous events implementation on 256 rows
with 40 fields. Linux x86-64 SIGPROF recorded instruction pointers over
eight CPU seconds per shape on CPU 2. Symbols come from nm. These are
sample shares by instruction address, not inclusive stack costs.

| Location | Attributes (1,990 samples) | Children (1,997 samples) |
| --- | ---: | ---: |
| pyexpat | 79.0% | 75.5% |
| libc, unresolved | 16.7% | 12.4% |
| ElementTree | 0.3% | 5.5% |
| Weave formats | 0.8% | 3.6% |

Position tracking and attribute scanning led named attribute costs.
Content tokenization and position tracking led child costs. The profiler
cannot reliably assign unresolved libc samples to callers. The design
shares a validated parse among consumers without changing Expat.

## Representation

[The compiler](demand.py) assigns one slot per distinct referenced path.
Unused bindings disappear. Each edge stores its parent, literal name,
attribute flag and optional destination slot. The native compiler validates
the edges and two-byte arithmetic instructions, builds sibling lists, and
unions descendant slot masks bottom up. The capsule owns all name storage.
Each call gets fresh traversal state and accumulators.

An XML record is a matching direct child of the document root. Child paths
use first complete match in document order. A final @name selects the
first such attribute. Use ElementTree expanded names for namespaces.
A transition is useful only if its mask intersects the slots still missing
from this row. On a miss, one depth marker skips matching until that
subtree closes. Parent links restore the previous state on matched exits.
Expat continues to validate ignored content. The numeric machine handles
signed ASCII decimals through 18 digits and checked 64-bit arithmetic.
Overflow, mixed text, missing operands and unsupported values can trigger
replay after parsing. No partial sums escape on failure.

```python
from demand import compile_plan

plan = compile_plan('row', {
    'price': ('order', 'price'),
    'qty': ('order', 'qty'),
    'tax': ('@tax',),
}, 'price*qty+tax', 'price*price', 'qty-tax')
assert plan('<r><row tax="2"><order><price>7</price><qty>3</qty></order></row></r>') == (23, 49, 1)
```

[The opt-in frontend](lower.py) compiles a narrow subset of trusted module
source. It recognizes single sums or tuples of sums over the same record
name, literal findtext paths of identifiers, row attributes and integer
addition, subtraction and multiplication. The [example](example.py) has
seven operand occurrences, three unique slots and four transitions.
Unsupported syntax stays in Python. Runtime guards and failed native
reductions retain the original function body. Explicit plans instead
replay using Plan.reference. The prototype assumes ordinary unmodified
ElementTree internals and complete exact str inputs. It does not support
arbitrary Python side effects, XPath, streaming replay or arbitrary arithmetic.
Limits are 255 edges, 32 distinct fields, 16 sums and 256 instruction words.

## Measurements

[Same-source comparison](application.csv) uses 512 rows. The original
function builds three trees. The hand-written single-parse control reuses
one tree and parses each operand once on these inputs. All variants use
the same CPython 3.16 build with the experimental parser installed.
Only the lowered function activates native events. The order column
uses 0 for original, 1 for single parse and 2 for lowered.

| Unused children per order | vs original | vs single parse | Requested bytes, original / single / lowered |
| --- | ---: | ---: | ---: |
| 0 | 21.44× (11.93–27.51) | 2.94× (2.42–3.58) | 3,141,523 / 452,841 / 11,999 |
| 38 | 10.88× (9.61–11.73) | 3.10× (2.69–3.66) | 13,626,181 / 3,947,727 / 16,679 |

The larger ratios include eliminating repeated parsing and path lookups.
The one-parse control is the more conservative comparison.

[First sweep](summary-31.csv) and [repeat](summary-79.csv) compare the
explicit plan with prior native events on the flat ensemble and a
single-tree loop on nested records with quantity as an attribute.
Raw rounds are in [31](times-31.csv) and [79](times-79.csv).

| Shape | Reference | First | Repeat |
| --- | --- | ---: | ---: |
| 2,048 × 2 attributes | events | 1.002× | 1.003× |
| 2,048 × 2 children | events | 1.007× | 0.985× |
| 256 × 40 attributes | events | 1.049× | 0.985× |
| 256 × 40 children | events | 0.848× | 0.950× |
| Nested, no unused children | single tree | 3.70× | 3.25× |
| Nested, 38 unused children | single tree | 3.34× | 3.15× |

Wide flat children showed a possible regression in both runs, with CPU
ranges crossing parity. Keep the existing specialization for simple queries.
The general flat plan returns a tuple and requested 173 more bytes per
call than the specialized scalar path. Binding is excluded. These are
cumulative warmed Python MEM/OBJ requests, not RSS or energy.

Both protocols use 16 randomized paired rounds per pinned CPU, reporting
the median of five per-CPU median process CPU time ratios. Ranges are CPU
extrema, not confidence intervals. The sweeps time two calls per sample
and the application times one. After timing, compilation was tightened to
require exact integer transition metadata. Timed execution code was unchanged.

## Reproduction

Build the events experiment and prerequisites first. Set W to the absolute
GIL Pipeline executable. Use a Linux x86-64 host with CPUs 1 through 5.

```sh
sh profile.sh
sh build.sh
sh check.sh
sh run.sh
```

[Verification](verify.py) passed 1,778 counted checks plus guard and
ownership assertions, normally and with ASan/UBSan on the new extension
(leak detection off). Tests include repeated prefixes, duplicate operands,
malformed ignored data, arithmetic overflow, byte splits, namespaces,
maximum slot and path depth, invalid programs and original Python fallback.
