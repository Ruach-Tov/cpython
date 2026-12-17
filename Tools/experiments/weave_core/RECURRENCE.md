# Recognizing and rendering affine recurrences

The opt-in [binder](recurrence.py) takes a Weave expression, the name of
one changing input and a snapshot of decimal constants. It recognizes
the update law in the existing numeric instruction stream. The caller
supplies the loop boundary and report columns. No interpreter hook or
automatic Python loop discovery is involved.

For example, a smoothing filter approaches a target by one eighth of the
remaining difference at each step.

```python
from recurrence import bind
plan = bind('float(x)+float(k)*(float(target)-float(x))', 'x',
            {'k': '0.125', 'target': '10.00'}, places=2)
print(plan.coefficients)  # (7, 1000, 8)
print(plan.render(plan.ticks('0.00'), 4, ((6, 0, 1, 0),)))
```

Each intermediate expression carries two exact rational coefficients,
the multiplier of the state and an offset. Addition and subtraction
combine pairs. Multiplication requires a constant operand. Division
requires a constant nonzero divisor. Cancellation can establish that
an operand is constant. Nonlinear products, state-dependent divisors,
zero divisors and missing state return None so callers can retain the
original computation. Invalid parameter strings and malformed expressions
raise errors. Coefficient growth is bounded during recognition.

The binder converts the result to integer units of the chosen precision.
For the 360-payment [printer](graph_consumers.py) the update is
`round_half_even((803 * previous_cents - 101336800) / 800)`.
The division is exact until rounding, including for negative ties. Rounding
occurs after each step. In particular three halvings of five units yield
2, 1, 0. Rounding only at the end would yield 1.

This contract uses integer ticks with one zero and an initial state on
the grid. It does not cover signed-zero formatting, Decimal context
effects, arbitrary Python callbacks, binary float semantics, or varying
parameters. The application must choose this contract explicitly.

## Emission

A column is (minimum width, weight of previous state, weight of new state,
constant in ticks). A second layout may replace the last row. In the
[adapter](bench_recurrence.py), interest is the payment minus the change
in principal. The final payment includes the residual, and the displayed
closing balance is zero. No mortgage-specific test appears in the binder
or the [native loop](affine_scan.c).

The renderer writes ASCII digits into a Unicode writer. Checked 64-bit
overflow in the update or any column discards private output and replays
the scan with Python integers. This costs time for late overflow. The
Python implementation also works without the accelerator. The native
version requires GCC or Clang overflow builtins.

## Results

[Raw wall times](recurrence.csv), in nanoseconds, cover 36 paired trials on
one pinned CPU with all six execution orders repeated six times. Medians
below are per complete schedule. Each warm sample averages 25 calls to a
bound printer. Fresh measurements include interpreter startup, imports,
binding, calculation, formatting, stdout capture and shutdown. The harness
loads the shared graph_consumers module in every mode, with the unrelated
SymPy import moved to the original script entry point.

| Scope | Original Weave graph | Decimal control | Fused scan |
|---|---:|---:|---:|
| Bound printer | 919.66 µs | 784.22 µs | 26.48 µs |
| Fresh interpreter | 31.272 ms | 31.086 ms | 30.315 ms |

The median paired graph / scan ratio was 34.22× warm and 1.036× fresh.
Approximate 95% paired bootstrap intervals were 33.76–35.02× and
1.009–1.053× respectively (12,000 resamples of trial indices with
replacement). Median paired fresh savings were 1.09 ms. These timings
combine arithmetic, avoiding intermediate object conversions and native
formatting. They do not isolate the contribution of each. The external
amortization CLI remains unchanged.

All three printers agreed byte for byte, including the final adjustment.
[Tests](check_recurrence.py) also cover 13,919 steps across named and
random affine examples, declines, ties, wide integers and overflow.
The same checks passed with ASan and UBSan, leak detection disabled.

## Reproduce

From this directory in the [graph environment](GRAPH.md), set W to the
absolute path to the built interpreter and run with assertions enabled.

```bash
tree=$(dirname "$W")
cc -O2 -Wall -Werror -shared -fPIC -I"$tree" -I"$tree/Include" affine_scan.c -o _affine_scan.so
"$W" check_recurrence.py
"$W" bench_recurrence.py > local-recurrence.csv
```
