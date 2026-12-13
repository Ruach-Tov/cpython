# Weave formatting instructions

Weave describes how to produce text. A producer binds fields and literals,
the native builder determines output size and width, and the renderer writes
a str or strict UTF-8 bytes. This opt-in experiment leaves Python syntax,
bytecode and the extension ABI unchanged.

```python
from common import field, render, template, text

turn, room = 42, 7
explicit = (text('[turn ') + field(turn, '03d') + text(' | room ')
            + field(room, '03d') + text('] >>> '))
parsed = template('[turn {:03d} | room {:03d}] >>> ', turn, room)
assert explicit == parsed
assert render(parsed, True) == f'[turn {turn:03d} | room {room:03d}] >>> '.encode()
```

The explicit form models a compiler emitting fields in evaluation order.
The template adapter parses simple positional and named placeholders. Both
produce the same descriptors. A C producer can call fusion_field directly
with a borrowed operand and an integer parameter. See append_prompt in
producers.c. This skips Python descriptor allocation. All routes share the
same 16-bit opcode field. Operands and state live separately as before.

| Instruction | Exact operand and parameter | Rendering |
| --- | --- | --- |
| FORMAT_DECIMAL | int with up to 64 magnitude bits, zero width 0–64 | Digit pairs, sign before padding |
| FORMAT_STRING | str with space padding up to width 64, negative parameter for left alignment | Lower to TEXT and optional static spaces |
| FORMAT_FLOAT | finite float with parameter −1 | Shortest decimal using the v5 kernel |
| FORMAT_FLOAT | float with 0–17 fixed places | Round once via PyOS_double_to_string and retain its ASCII buffer until cleanup |

Widths count code points. One-byte destinations receive integer and shortest
float digits directly. Wider destinations use a stack buffer. The numeric
alphabet passes through JSON string and HTML filters unchanged. Strings run
through the existing filters. Nonfinite default floats use Python formatting
because JSON spells them differently.

The adapter eagerly runs conversions and unsupported field formatting,
including subclass hooks, and retains their text. This prevents callbacks
from running again on replay or fallback. Templates with nested specs,
attribute/index lookup, unsupported syntax or missing arguments go to
str.format as a whole before any field callbacks. A plan binds current values.
Reusing a plan reuses those values and any custom formatting results.
This is a prototype for ordinary calls, with no guarantee of identical
tracebacks, object identity or allocation timing.

## Reproduce

Follow [common build prerequisites](COMMON.md) and install the pinned wheel
from [the Cave benchmark](CAVE.md). Work in the same scratch directory.

```sh
bash common.sh "$V5"
PYTHONMALLOC=debug python3 -X dev test_format_fields.py
for cpu in 1 2 3 4 5; do
    PYTHONHASHSEED=1 taskset -c "$cpu" python3 bench_format_fields.py >"format_fields_$cpu.csv"
done
python3 summarize_fields.py format_fields_?.csv
```

The nine tests cover plan equivalence, numeric boundaries, 10,000 seeded
binary64 bit patterns, Unicode widths and surrogates, conversions, callback
order, exceptions, mixed filters, malformed descriptors and cleanup. They
passed with the debug allocator and with the common extension compiled under
ASan and UBSan as in COMMON.md. The interpreter and linked v5 objects were
uninstrumented. Existing common, native, transform, variable, batch, tile,
lanes and classes tests passed on the ordinary build.

## Long Cave route prompt measurements

Capture the 727 turn and room pairs once, including checkpoint prompts. Verify
each producer against the f-string on every pair before timing. Each timed
loop includes a common Python wrapper, construction and result disposal.
No game execution, prompt lookup, I/O or terminal rendering is timed.
The native example hardcodes the prompt shape, builds five instructions per
call and binds fresh values. The adapter parses and binds on each call.

Stock CPython 3.12.16 on a shared AMD EPYC 9V74. Five sequential processes
pinned to different CPUs, 21 shuffled rounds per process, process CPU time.
Each round replays the pairs 32 times per case, four for the slower adapter.

| Producer | str ns | UTF-8 ns |
| --- | ---: | ---: |
| f-string | 456 | 502 |
| str.format | 445 | 499 |
| Native Weave | 208 | 222 |
| Python template adapter | 3,980 | 3,944 |

Times are medians of process medians. The [summary](format_fields_summary.csv)
also pairs ratios within rounds before taking medians. Native speedup over
f-strings was 2.27× for str (2.18–2.65× across processes) and 2.45× for
UTF-8 (2.08–2.65×). Ranges describe variation across processes, not confidence
intervals. The Python adapter loses substantially on this tiny workload.
The next comparison should bind new values to a reusable parsed template
in C. These figures do not estimate whole-game or general f-string speedups.
