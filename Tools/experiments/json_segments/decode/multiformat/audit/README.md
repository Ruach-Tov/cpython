# JSON and array regression check at c8be714

[Per-CPU time ratios](ratios.csv) divide reference time by revised time.
The last columns give the median and extrema across logical CPUs, without
assuming independence. The shared AMD EPYC 9V74 host had substantial
runtime variation. Some experiments overlapped. These are exploratory
comparisons of selected workloads, with no energy measurement.

## Configurations

* Stock is the 061e71b CPython 3.16 GIL build used in the earlier
  [JSON comparison](../../../../unicode_fusion/bytecode/pool/radix/pipeline/json/).
* Both experimental arms use the same Weave interpreter and the same
  opt-in split v5 encoder at -O2 via that comparison's binding.switch(True).
  Put either ../fusion/opt or ../fixed/opt first on PYTHONPATH before
  importing json to select the corresponding scanner. The matrix sink
  itself is never requested by the standard benchmarks.
* For NumPy, use the Python 3.12 initial and cursor extensions built by
  [measure.sh](../fixed/measure.sh) and the transform returned by
  [jobs](../fixed/sample_fixed.py) with float32 and old=False.

## Measurements

pyperf 2.11.0 ran the pyperformance 1.14.0 json_dumps, json_loads and
richards scripts with -p 1 -n 5 -w 2 and 5, 100 and 1 loops respectively.
Use PYTHONHASHSEED=1, separate bytecode cache prefixes, and inherit these
and PYTHONPATH in workers. Use the six build orders SFR, FRS, RSF, SRF,
FSR, RFS on CPUs 1 through 6 (stock, fusion, revised). Divide within-CPU
median wall times. Versus fusion the three ratios were 0.957, 0.958 and
0.931. Even the unrelated Richards control varied from 0.61 to 1.21.

For rows t and c use the earlier paired.py protocol with stock, fusion
and revised persistent workers on each CPU. Check output digests, rotate
build order each round, and take the median of nine paired process CPU
time ratios. Run t uses 5 ms calibration, the original dumps counts and
the loads benchmark's three documents. Run c repeats EMPTY and runs
Richards with 14 ms calibration. The mixed dumps result was 1.320x
stock and 0.999x fusion. Loads measured 1.167x and 1.011x. EMPTY
remains a watch item at 0.980x and 0.984x fusion.

For the separate custom matrix pyperf rows use bench_time_func with
process_time, 8 loops, 2 warmups, 7 values and alternating build order
across CPUs 1 through 8. Fixed and late ratios had wide ranges and
medians of 0.996 and 0.857. For recheck and repeat use
[compare.py](../fixed/compare.py) full with seeds 877 and 1877, initial
and cursor only, fixed and late float32, CPUs 1 through 8 and 36 paired
rounds each. Output bytes agreed. Tight interleaving gave 1.110x and
1.091x on fixed, 1.070x and 1.050x on late. Favor paired comparisons
for managing time drift, especially given the discordant late results.

The EMPTY control repeats c with 21 rounds, seed 513 plus CPU, and
workers revised A, fusion, revised B. Relative to A, B measured 0.981x.
Relative to fusion, B measured 1.009x. The apparent two percent loss
is comparable to variation between identical builds. This cannot rule
out a small regression.
