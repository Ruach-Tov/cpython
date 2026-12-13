# Propagating absence through string padding

This is an opt-in extension of [the join proof](../README.md). The
[experimental compiler](../padding.py) recognizes an explicit direction
(<, >, ^), optional one-code-point fill, static minimum width or a {}
runtime width operand, and the s presentation. Use only validated
compile_pad results. No changes to Python bytecode or installed modules.

```python
from padding import compile_pad

column = compile_pad('>{}s')
assert column.bind(10) == compile_pad('>10s')
assert column.renderer()(5, '42') == '   42'
assert column.excludes_after_str('\r\n\x1b', [1.25, -3], '\t', 10)
unsafe = compile_pad('\x1b>3s')
assert unsafe.excludes('\x1b', ['abc'])
assert not unsafe.excludes('\x1b', ['ab'])
```

The native pass checks source and separator properties as before.
For exact strings the fill contributes iff the width exceeds the
code-point length. The separate excludes_after_str operation models
explicit str conversion before padding. A numeric alphabet alone gives
no exact length, so a forbidden fill at positive width conservatively
declines the proof for numbers. The C pass charges padded lengths to
its safety budget. A False result means unknown. It never establishes
presence. This does not model arbitrary numeric format specifications.

The renderer lowers left and right alignment to ljust and rjust on
exact strings. Centering puts an odd extra character on the right
as required by format. An in-memory adapter supplies the original
tabulate functions for unsupported operands. It uses runtime widths
computed by tabulate, including adjustments for visible width.

## Two different experiments

In the CLI comparison both workers already have the original proof
enabled. Only the candidate installs compiled padding renderers.
The printer still displays its formatted cells. Median allocator requests
went from 27,792 to 22,642 and requested bytes from 3,758,865 to 3,173,239.
These are cumulative requests, not peak usage.

The separate padded_scan kernel uses 1,804 original table values,
including the shorter totals row. It asks whether tab-joined width-12
str conversions contain ANSI sequences or line breaks. The reference
realizes the fields, joins and searches. The candidate proves absence
or executes the same reference on failure. Compilation and input setup
are outside timing. This synthetic query does not occur in the printer.

See the [first sweep](summary.csv) and [repeat](repeat/summary.csv).
The base and proof columns refer to the two variants described here.
Use the [parent environment and timing protocol](../README.md), including
the rebuilt extension. From the properties directory run

```bash
set -e
bash build.sh
"$W" -X pycache_prefix="$CACHES/w" -X dev -m unittest test_padding test_properties
export WEAVE_PAIR=padding
for i in 1 2 3 4 5; do python3 bench.py "$i" > "pad/cpu-$i.csv"; done
for i in 5 4 3 2 1; do python3 bench.py "$i" > "pad/repeat/cpu-$i.csv"; done
python3 report.py pad
python3 report.py pad/repeat
unset WEAVE_PAIR
```
