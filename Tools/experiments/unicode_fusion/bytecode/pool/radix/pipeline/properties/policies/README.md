# Shared character exclusion policies

Compile an ASCII rejection set once. The same callable tests individual
default str conversions and supplies the alphabet to the existing join,
separator and padding proof.

```python
from _properties import policy, excludes
html = policy("&<>\"'")
assert html(-1.25)
assert not html("A&B")
assert excludes(html, ", ", ["id"], [[1, 2.5]], 8, " ")
assert not excludes(html, "&", [], [[1, 2.5]])
```

True certifies absence only. False means unknown. Exact floats, bounded
integers, None and booleans use conservative alphabets before rendering.
Exact strings still need inspection. No result cache or str ABI change.
This covers character-wise transformations with ASCII triggers only.
It does not certify safety in arbitrary HTML, script or URL contexts.

[Adapters](consumers.py) are opt-in experiments for pinned call sites.
The harness temporarily rebinds the template's escape global or Rich
text module's strip_control_codes and restores it after each measurement.
No automatic compiler rewrite. Assumes standard library bindings and
unmodified library implementations. Jinja retains the Markup wrapper and
delegates unknowns including __html__ and subclasses. Rich checks the live
table for keys outside the policy. A bound unary consumer holds a strong
reference to its original table, checks the text first and performs normal
translation on misses. Only use at unary sites with stable default binding.
Returned string identity and tracing can differ.

## Measurements

[GIL Pipeline](../../README.md), frozen ensemble holdouts with output
hashes checked. Ratios are original over experimental process CPU time
on the same interpreter, median of five pinned CPU medians, 12 paired
rounds each, alternating first method. The second sweep reversed CPU and
mode order. See [paired timings](timings.csv) and [summary](summary.csv)
for CPU ranges (descriptive, not confidence intervals), allocation requests
and cumulative bytes per operation. The first pure/native runs preceded
addition of the bound translator. The repeat used the final extension.
Capture and proof counts are outside timings.

| Workload | First | Repeat |
| --- | ---: | ---: |
| Jinja, Python MarkupSafe | 1.117 | 1.209 |
| Jinja, C MarkupSafe | 1.018 | 1.024 |
| Jinja, C MarkupSafe, all dirty replay | 0.945 | 0.788 |
| Rich, Python adapter, all dirty replay | 0.564 | 0.564 |
| Rich, bound, all dirty replay | 1.265 | 1.232 |
| Rich, bound, captured calls | 1.784 | 1.629 |
| Rich, bound, full table | 1.009 | 0.985 |

Jinja accepted 1728/1728 calls over 32 renders, 1152 numeric. Requests
fell by 90 per render against Python MarkupSafe and were unchanged
against C. Rich accepted 2736/2736 strings over eight renders, saving
429 requests and 23210 requested bytes per table. Neither full Rich nor
C-backed Jinja demonstrates a clear timing win. Dirty HTML incurs a
redundant check. Keep this experimental and test a scalar-only strategy
before extending dispatch. The Rich dirty control also benefits from
removing the Python wrapper, independently of exclusion.

## Replay

Use the parent build.sh with W set to an absolute Pipeline python.
Set BLIND to the holdout dependencies directory containing Jinja2 3.1.6,
Rich 15.0.0 and MarkupSafe 3.0.4 including _speedups.c. Include those
dependencies, unicode_fusion, _requests and pinned tabulate on PYTHONPATH.
From properties with CPUs 1 to 5 available

```bash
bash build.sh
export PYTHONPATH="$PWD:$PWD/policies:$PYTHONPATH"
"$W" -X dev -m unittest test_properties test_padding test_policy
cd policies
bash run.sh
```
