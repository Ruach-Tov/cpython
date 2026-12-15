# Progressive exact division

The experimental [ratio compiler](RATIO.md) can start an exact division
plan in a decimal loop. It switches to a second loop only when a reduced
denominator survives after absorbing factors of two and five. Both loops
come from one instruction definition in [the patch](progressive_ratio.patch).
The 16-byte slot now holds a signed 64-bit coefficient, a 32-bit exponent,
a 16-bit sign field and a 16-bit denominator. Instructions remain two bytes.

For 12.34 × 100 + 1/12, the decimal loop completes the product and reduces
1/12 to 25 × 10⁻² / 3. The continuation starts at the addition with both
operands still live. It never rereads the inputs or repeats the division.
If the division is last, the sink can consume the result directly.
Cancellation restores the decimal representation for that value. The loop
remains ratio-aware for the rest of the row because other stack slots can
still contain ratios. Bounds failures resume in Python with the live stack.
Each new row starts in the decimal loop.

The implementation also cancels common powers of two before gcd, handles a
power-of-two divisor via a checked power-of-five lookup and switches to
64-bit normalization as soon as the coefficient fits. Timings measure the
combined changes. They do not isolate the contribution of loop splitting.

## Measurements

[First run](handoff-results.csv) · [Raw pairs](handoff-pairs.csv) ·
[Repeat](repeat/handoff-results.csv) · [Repeat pairs](repeat/handoff-pairs.csv)

Speedups are paired time ratios over native decimal v1 and the previous
scaled ratio engine, respectively. Each cell gives both runs.

| Workload | vs decimal v1 | vs scaled ratio |
|---|---:|---:|
| Powers of two | 1.09× / 1.09× | 1.27× / 1.25× |
| Powers of five | 0.95× / 0.99× | 1.09× / 1.14× |
| Mixed terminating | 1.04× / 1.01× | 1.16× / 1.17× |
| Exact integer quotient | 1.00× / 0.98× | 1.20× / 1.20× |
| Mixed division | 6.35× / 6.95× | 1.06× / 1.11× |
| Thirds to binary32 | 23.12× / 24.44× | 1.14× / 1.20× |
| Thirds followed by cancellation to JSON | 30.95× / 31.75× | 1.10× / 1.07× |
| Two ratios | 21.70× / 22.99× | 1.03× / 1.04× |
| Forced invoice without division | 0.95× / 0.98× | 1.14× / 1.18× |

The [harness](bench_handoff.py) forces each engine independently on 512
synthetic rows per fixture. The experimental router keeps division-free
plans on the original engine. The benchmark checks all outputs against
the Python exact evaluator before timing. Each warmed CPython 3.16 process
visits four pinned CPUs, running all six engine orders per CPU with six
row sweeps per observation. We summarize process CPU time by the median
of per-CPU median paired ratios. Absolute times are separate medians.
CSV min/max columns give the range across CPU medians, not confidence
intervals. For powers of two the repeat range against decimal v1 was
0.991–1.159×. Small differences varied by CPU. No energy measurements.

## Reproduction

Set W to the absolute CPython executable path as in the Core build.
Run from this directory with a GCC or Clang build supporting 128-bit
integers and a C-backed decimal module.

```bash
bash build.sh
export PYTHONPATH="$PWD/clean:$PYTHONPATH"
DEST=radix PROGRESSIVE=0 bash build_ratio.sh
export DEST=progressive PROGRESSIVE=1
bash build_ratio.sh
PYTHONPATH="$PWD:$PYTHONPATH" "$W" progressive/verify_decimal.py
"$W" verify_ratio.py
"$W" verify_handoff.py
DEST=handoff_audit EXTRA_FLAGS=-DWEAVE_HANDOFF_AUDIT bash build_ratio.sh
DEST=handoff_audit "$W" verify_handoff.py --audit
DEST=radix "$W" bench_handoff.py >handoff-results.csv
```

The [transfer checks](verify_handoff.py) verify the next instruction,
stack depth and residual denominator in a separate audit build. Ordinary
and ASan/UBSan builds passed 16,128 new factor and boundary cases, 36,000
two-ratio cases, 50,400 differential cases and 10,008 binary32 comparisons.
Sanitizers covered the progressive extension with leak detection disabled.
IBM division coverage remained 355 native calculations out of 413 eligible.
The experiment leaves default Weave and ordinary Python semantics unchanged.
