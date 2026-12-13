# Retiring satisfied consumer queries

The [packed classifier](../README.md) computes one bit per ASCII trigger
set. For example a double quote triggers HTML metacharacter handling, JSON
escaping and CSV quoting. Only the ESC query remains in the four-rule case.

```python
from _properties import pack, policy
from pack_cases import rules
run = pack(tuple(map(policy,rules[:4])), "retire")
assert run("", ('"' + "a"*4096, "b"))[0] == 0b1011
assert run("", ('"' + "a"*4096, "\x1b"))[0] == 0b1111
```

Two optional modes use [the remaining-rule loop](remaining.h) for vector
runs of at least 256 bytes. Both carry the hits between fragments. Check
all 64 bytes in a block together. The pending mask suppresses previously
seen bits. While multiple rules remain the permutation still returns
them all for the same cost. For one remaining singleton trigger, switch
to comparing the target byte during copying, or memchr with no copy.
The 128-byte lookup table now has eight more bytes of singleton metadata.
If all are satisfied, finish copying without further classification or
return immediately when scanning. An empty or multi-character trigger set
never takes the single-byte specialization. Portable and short inputs
retain ordinary packed classification.

* auto is unchanged. It tests for full coverage after the first 64 bytes
  of long runs and then ORs flags without checking progress each block.
* probe checks until the first block without progress, then reuses the
  ordinary packed kernel, which can still detect full coverage on entry.
* retire tests for progress every block until the last rule is resolved.

## Comparison

Run bash run.sh and bash scan.sh here with the [parent setup](../README.md).
The first appends a space and b to a long field, except prefix which
prepends a separate quote and space. The second joins a single exact
string and thus needs no data copy. All return the same mask and exact
output. The leading quote satisfies three rules. last_in_second_block
places ESC at offset 64, last_halfway at half length, last_at_end at
the final byte, and quote_only never triggers ESC. partial triggers
only HTML. staged satisfies HTML, JSON and CSV in successive blocks.
clean contains only a characters.

Two randomized sweeps in opposite CPU order, five pinned CPUs and
twelve paired process CPU time rounds per CPU. Ratios are auto time
over candidate time. Ranges are extrema of CPU medians, not confidence
intervals. Raw times are ns per call, excluding compilation.

## Findings for 64 KiB

| Situation | Probe sweeps | Retire sweeps |
| --- | --- | --- |
| Scan, ESC at offset 64 | 9.41x / 9.52x | 8.89x / 9.61x |
| Scan, ESC halfway | 2.84x / 2.61x | 2.88x / 2.73x |
| Scan, ESC absent after quote | 1.45x / 1.46x | 1.45x / 1.44x |
| Scan, clean | 0.90x / 1.02x | 0.64x / 0.66x |
| Copy, ESC at offset 64 | 1.12x / 1.09x | 1.12x / 1.14x |
| Copy, clean | 1.02x / 1.07x | 0.84x / 0.86x |

The large gain depends on getting down to one remaining byte early
and being able to skip reading the suffix. A required copy still has
to move those bytes. Probe usually captures the advantage with a smaller
penalty for clean input. Keep both opt-in and auto as the default.
