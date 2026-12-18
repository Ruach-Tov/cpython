# Weave · A user's guide

Ruach Tov Collective · December 2026 · weave-rolling-moments-v1

An experimental compiler for ordinary Python programs. Run a script, inspect the mathematics behind a shortcut, and check the answer against ordinary execution.

## Build the fork and run a script

Weave looks for calculations it can replace with cheaper, equivalent ones. Start with a script that averages the cost of assigning eight employees to eight jobs.

### 1   Get the version used in this guide

On Linux, install Git, a C compiler, Make and the CPython build dependencies. The release tag selects a fixed version of the experiment.

```bash
git clone --depth 1 --branch weave-rolling-moments-v1 \
  https://github.com/Ruach-Tov/cpython.git weave-cpython
cd weave-cpython
./configure
make -j4
```

Use the local binary from the checkout root. No system installation is needed.

### 2   Check the interpreter

```bash
./python --help-xoptions | grep weave
D=Tools/experiments/weave_core/support
./python -X weave=explain "$D/accountant.py"
```

Look for both Weave options in the help output. The script prints this answer on standard output.

```text
Average assignment cost: $863.00
```

On standard error, look for `reduced` and `skipped enumeration of 40,320 permutations`.

### Keep the same shell open

Later commands reuse `D`. If you open another shell, return to the checkout root and set it again. On systems that build `python.exe`, use that local filename throughout.

[Release and source archive](https://github.com/Ruach-Tov/cpython/releases/tag/weave-rolling-moments-v1) · [CPython build guidance](https://devguide.python.org/getting-started/setup-building/)

## Read a decision

Explain mode executes the script. Only run code you trust.

| Invocation | What to expect |
|---|---|
| ./python file.py | Baseline in this fork, with the main-script hook off. |
| ./python -X weave=explain file.py | Run and report decisions on standard error. |
| ./python -X weave=on file.py | Run quietly. Analyze a function as work accumulates. |

### Separate the answer from the explanation

```bash
./python "$D/accountant.py" > plain.txt
./python -X weave=explain "$D/accountant.py" > result.txt 2> plan.txt
cmp plain.txt result.txt
cat plan.txt
```

A silent `cmp` means the files match. Look for `reduced |` to confirm a call used the shortcut. A proposed formula alone only shows a candidate.

### Try both paths in one file

Save this as `try_weave.py` in the checkout root.

```python
def distance(xs):
    return sum((x - y)**2 for x in xs for y in xs)

print(distance(list(range(256))))
print(distance([1.0] * 256))
```

```bash
./python -X weave=explain try_weave.py
```

The first call reduces 65,536 pairs to two sums and returns `715816960`. The second returns `0.0` via the original loop. Look for `exact integers required`.

[How explain mode works](https://github.com/Ruach-Tov/cpython/blob/weave-rolling-moments-v1/Tools/experiments/weave_core/support/EXPLAIN.md)

## From assignments to pairs

How much of each arrangement contributes to the result?

### Why the accountant can skip 40,320 assignments

Across all assignments, each worker gets each job exactly 7! times. The mean total cost is the sum of the eight row averages.

```text
Average cost = sum of all 64 matrix entries / 8
```

For your own costs, use a square matrix of built-in lists or tuples with integer entries. The answer is an average. Finding the cheapest assignment is a different problem.

[Open accountant.py](https://github.com/Ruach-Tov/cpython/blob/weave-rolling-moments-v1/Tools/experiments/weave_core/support/accountant.py) · [Recognized permutation forms](https://github.com/Ruach-Tov/cpython/blob/weave-rolling-moments-v1/Tools/experiments/weave_core/support/RECOGNITION.md)

### Why a million pairs can become two sums

```bash
./python -X weave=explain "$D/distance.py"
```

The script sums squared gaps over all ordered pairs of 1,024 integers. Each square occurs n times on each side. The cross term factors into a product of sums.

```python
xs = list(range(1024))
M1 = sum(xs)
M2 = sum(x*x for x in xs)
answer = 2 * len(xs) * M2 - 2 * M1**2
print(answer)
```

This prints `183251763200` using a linear number of arithmetic operations.

### What to try next

Try exponent 3. Each pair cancels its reverse. Weave still checks the input types because objects can customize subtraction.

[Open distance.py](https://github.com/Ruach-Tov/cpython/blob/weave-rolling-moments-v1/Tools/experiments/weave_core/support/distance.py) · [Power sums and limits](https://github.com/Ruach-Tov/cpython/blob/weave-rolling-moments-v1/Tools/experiments/weave_core/support/MOMENTS.md)

## What changes in a triangle?

The inner loop now stops at the current index. A pair and its reverse no longer both contribute. That changes which shortcuts are valid.

```bash
./python -X weave=explain "$D/triangle_demo.py"
```

```python
sum((xs[i] - xs[j])**3
    for i in range(len(xs)) for j in range(i))
```

In the diagram, each row fixes i and each column fixes j. The teal cells are the strict lower triangle. The full square also contains the reverse pairs and diagonal.

### Reverse the input and compare

```text
squared 357908480 357908480
cubed 54974183296 -54974183296
```

The two columns use the same values in opposite orders. Squared gaps are symmetric, so Weave removes the diagonal and halves the full sum. Cubed gaps change sign. Weave keeps running sums of earlier powers and adds each row before updating those sums.

[Open triangle_demo.py](https://github.com/Ruach-Tov/cpython/blob/weave-rolling-moments-v1/Tools/experiments/weave_core/support/triangle_demo.py) · [Read the derivation](https://github.com/Ruach-Tov/cpython/blob/weave-rolling-moments-v1/Tools/experiments/weave_core/support/TRIANGLES.md)

## Reuse the overlap

A moving average asks for a new answer at each position. Adjacent windows share almost all their samples.

```python
def lowpass(samples, width):
    return [sum(samples[i-width:i]) / width
            for i in range(width, len(samples)+1)]
```

For example, [3, 7, 2, 8] sums to 20. Slide to [7, 2, 8, 5] by subtracting 3 and adding 5.

The four-sample sketch illustrates the update. The optimizer uses a minimum width of 16 and needs at least 32 samples beyond the width. The demo uses 8,192 samples and a width of 256.

### Check the response to one impulse

```bash
./python -X weave=explain "$D/lowpass_demo.py"
```

```text
7937 outputs with 256 samples at 4.0
```

One sample has height 1,024. Every complete window containing it has average 4.0. The demo checks both edges of the response, including the surrounding zeros.

The rolling sum stays integral. Each output uses the original division. Floating-point input samples run the source loop because reordering additions could change the answer.

[Open lowpass_demo.py](https://github.com/Ruach-Tov/cpython/blob/weave-rolling-moments-v1/Tools/experiments/weave_core/support/lowpass_demo.py) · [Window rules and timings](https://github.com/Ruach-Tov/cpython/blob/weave-rolling-moments-v1/Tools/experiments/weave_core/support/WINDOWS.md)

## Where rounding happens

Two algebraically equivalent variance formulas can disagree in Python. Weave preserves the arithmetic order outside the sums, including where each division occurs.

```bash
./python -X weave=explain "$D/rolling_demo.py"
```

The example alternates a trillion and a trillion plus one. In each even window the samples sit half a unit from the mean, so their mathematical variance is one quarter.

```text
Variance with integer numerator 0.25
Variance with two rounded means 0.0
Covariance with reversed signal -0.25
```

### Read the formulas side by side

```python
# w is the width, S the sum, Q the sum of squares
(w * Q - S**2) / (w * w)     # divide last
Q / w - (S / w)**2           # divide before subtraction
```

The first expression subtracts two exact integers. In the second, both large floating-point terms round to the same value before subtraction. Enabling Weave leaves this distinction intact.

### Read the running state

For variance, look for the sample sum and the sum of squares. Covariance needs the two signal sums and the sum of aligned products. Each shift removes the old terms and adds the incoming terms.

Use equal-length lists or tuples of built-in integers. Both signals must use the same slice boundaries. The example reverses one signal, so every positive deviation meets a negative one.

[Open rolling_demo.py](https://github.com/Ruach-Tov/cpython/blob/weave-rolling-moments-v1/Tools/experiments/weave_core/support/rolling_demo.py) · [Rolling moments and tests](https://github.com/Ruach-Tov/cpython/blob/weave-rolling-moments-v1/Tools/experiments/weave_core/support/ROLLING.md)

## Measure your own program

Check the result first. Then measure quiet execution on the same interpreter, with the same data and the same output destination.

```bash
./python "$D/rolling_demo.py" > plain.txt
./python -X weave=on "$D/rolling_demo.py" > quiet.txt
cmp plain.txt quiet.txt
```

For timing, replace the demo with your own trusted script. Use a fresh process for command-line latency. For a long-lived application, warm up the function and time repeated calls inside the script. Alternate run order and report medians and variation.

### Example results from the tagged build

Population variance on 2,048 integer samples. Each ratio divides median elapsed times without and with quiet Weave. Repeated calls used seven process pairs. Fresh runs used nine.

| Width | Measurement | Plain | Quiet | Speedup |
|---|---|---|---|---|
| 256 | Warm call | 22.28 ms | 0.62 ms | 36.05× |
| 256 | Fresh process | 52.12 ms | 20.18 ms | 2.58× |
| 1,024 | Warm call | 45.77 ms | 0.44 ms | 103.12× |
| 1,024 | Fresh process | 80.27 ms | 25.98 ms | 3.09× |

These synthetic measurements came from a shared host. At width 1,024, paired warm speedups ranged from 70× to 176×. At width 16, fresh covariance was slower in eight of nine pairs. Your script may see no gain.

### Run the checks from the checkout root

```bash
(cd "$D" && ../../../../python -m unittest check_explain \
  check_moments check_triangles check_windows check_rolling)
```

[Method and raw results](https://github.com/Ruach-Tov/cpython/blob/weave-rolling-moments-v1/Tools/experiments/weave_core/support/ROLLING.md) · [Benchmark driver](https://github.com/Ruach-Tov/cpython/blob/weave-rolling-moments-v1/Tools/experiments/weave_core/support/bench_rolling.py)

## Find your next experiment

### If you see no reduction

Check `./python --help-xoptions` first. An interpreter can accept an unfamiliar -X option silently. Use the fork’s local binary and pass a .py file directly. The hook examines top-level synchronous functions in that file. It does not rewrite imported modules, interactive input, -c or -m.

Start with a working demo. Change one detail at a time. Check for filters, custom types, shadowed builtins, unequal lengths and unsupported bounds. Small calls may stay in Python. Explain mode can describe a plan before it runs. Quiet mode can defer compilation across calls.

Use stable inputs and trusted code. Added helper names, imports, tracing and audit events can be observable. Compare output and side effects before relying on a result.

### Beyond the command-line examples

Weave began with JSON serialization. The repository also contains experiments in deferred Unicode assembly, format-independent data processing and exact arithmetic. These have their own setup instructions. The two switches in this guide do not activate every prototype.

[JSON experiments](https://github.com/Ruach-Tov/cpython/blob/weave-rolling-moments-v1/Tools/experiments/json_segments/README.md) · [Unicode assembly](https://github.com/Ruach-Tov/cpython/blob/weave-rolling-moments-v1/Tools/experiments/unicode_fusion/README.md) · [Weave Core](https://github.com/Ruach-Tov/cpython/blob/weave-rolling-moments-v1/Tools/experiments/weave_core/README.md)

[Numeric preservation](https://github.com/Ruach-Tov/cpython/blob/weave-rolling-moments-v1/Tools/experiments/weave_core/NUMERIC.md) · [Research chapters](https://github.com/Ruach-Tov/cpython/blob/weave-rolling-moments-v1/Doc/weave/README.md)

### Tell the Collective what happened

Share a small, public example with invented data. Include the tag, platform, input size, command, plan text and expected versus actual result. For performance reports, include both timings and whether they include startup. Slowdowns and missed opportunities are especially useful.

Use the fork’s Discussions for questions and its issue tracker for reproducible problems. Remove private paths, data and credentials before posting.

[Discussions](https://github.com/Ruach-Tov/cpython/discussions) · [Fork issues](https://github.com/Ruach-Tov/cpython/issues) · [Release history](https://github.com/Ruach-Tov/cpython/releases)
