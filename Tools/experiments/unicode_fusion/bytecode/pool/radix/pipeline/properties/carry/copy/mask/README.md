# One bit per known ASCII trigger set

This opt-in experiment binds one to eight consumer queries to a join.
It assumes that the output and the answers are all needed and that the
caller already knows which policies to use. There is no automatic
discovery of consumer sites or change to the Python string representation.

```python
from _properties import pack, policy
from pack_cases import rules
classify = pack(tuple(map(policy, rules[:4])))
hits, output = classify(" ", ("a", '"b"'))
assert output == 'a "b"'
assert hits == 0b1011
```

Bit i is set when at least one character in the final string belongs to
set i. The example uses HTML metacharacters, mandatory JSON string
escapes, ESC, and CSV quoting triggers for a comma-separated dialect.
A quote sets bits 0, 1 and 3. The remaining four benchmark queries test
tab, percent, equals and colon. These are independent character queries,
not full encoders. In particular ESC presence does not parse ANSI, and
ASCII absence says nothing about non-ASCII escaping or context.

[Compilation](pack.h) builds a reusable 128-byte lookup table. The
callable also owns the compiled policy tuple and mode for the experiment.
Each invocation converts the tuple fields with str in order and returns
a Python integer mask and exact str. [Collection](collect.h) ORs the
matching bits across fields and separators. On AVX-512 VBMI/BW the
lookup uses two 64-byte registers, one permutation per block and a mask
excluding Latin-1 bytes above 127. Scalar paths cover tails, wider strings
and portable builds. After a first block containing all outstanding
triggers in a run of at least 2048 bytes, remaining whole blocks can use
bulk copy. This shortcut also works across piece boundaries. Once all
bits are set, no further tests are needed to determine the answer.

## Comparison

The optional second positional argument to pack selects the strategy.
Every strategy uses one native call, the same field conversion and the
same result format. The benchmark supplies ready tuples and includes
building and returning the output. Table setup is measured separately.

| Mode | Execution |
| --- | --- |
| repeat | Ordinary join, then one optimized early-exit scan per policy |
| alphabet | Collect exact ASCII membership during copy, then intersect each policy |
| scan | Ordinary join and one packed scan |
| copy | Collect packed bits while copying |
| auto | Use the existing copy heuristic, otherwise scan once with packed bits |

Auto attempts fusion for two or three one-byte fields with a field or
separator of at least 2048 bytes on a supported CPU. Auto is the default
only for this experimental API. It is deliberately the same heuristic
as in the preceding experiment, without tuning for the new workloads.

[Main](bench.py) uses five CPUs, ten randomized paired process CPU time
rounds per CPU and two sweeps in opposite CPU order. [Focus](focus.py)
uses twelve longer rounds on the same five CPUs. The setup column times
pack on previously compiled policies, including releasing the callable.
Speedup is the median of CPU medians of paired baseline/strategy ratios.
Ranges give the five CPU medians' extrema, not confidence intervals.
Time columns in the focus summary are separately aggregated medians in
ns and do not necessarily divide to the paired ratio. Main times files
include warmed allocator requests and requested bytes per call, measured
in separate batches, not live memory. All workloads check text and bits
against Python. These are synthetic kernels on a shared AVX-512 VM.

## Reproduce

From properties, use the matching GIL Pipeline build and dependencies
from the [copy experiment](../README.md). Include _requests on PYTHONPATH.

```bash
bash build.sh
export PYTHONPATH="$PWD:$PWD/policies:$PWD/carry:$PWD/carry/copy:$PWD/carry/copy/mask:$PYTHONPATH"
"$W" -X dev -m unittest test_properties test_padding test_policy test_carry test_copy test_pack
cd carry/copy/mask
bash focus.sh
bash run.sh
```

## Results before any partial retirement

[Longer runs](focus-summary.csv) versus repeated SIMD scans, including output.
For the 4096 and 65536 cases the first field contains that many ASCII
a characters followed by a space separator and b. These tests keep all
policies clean. The four-rule setup took roughly 0.6 microseconds in
addition to the times shown, so reuse the compiled classifier.

| Field | Two rules | Four rules | Eight rules |
| --- | ---: | ---: | ---: |
| 4096 | 1.76x | 2.94x | 4.62x |
| 65536 | 2.89x | 4.21x | 9.27x |

Four rules also beat full alphabet accumulation by 3.32x and 4.69x
respectively. Relative to a single packed scan after joining, the
corresponding ratios were 1.10x and 1.12x. The 4096 four-rule case
requested 4139 bytes in one allocation for all five strategies. This
excludes setup. The [pilot](pilot/focus-summary.csv) had no first-block
shortcut and ran at 0.59x on early64k. With the shortcut the ratio was
1.02x. In the main sweeps a single rule on wide text ran at 0.64x and
0.58x, and two on 16-character text at 0.88x and 0.92x. Keep direct
scans available. These results do not justify replacing all scans.

[Incremental retirement](retire/README.md) tests removing satisfied rules and specializing the remaining search.

[Dispatch by remaining mask](dispatch/README.md) compiles reachable search states and measures the opt-in executor.
