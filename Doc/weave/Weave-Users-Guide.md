# Weave · A user's guide

Ruach Tov Collective · December 2026 · weave-rolling-moments-v1

An experimental compiler for ordinary Python programs. Run a script, inspect the mathematics behind a shortcut, and check the answer against ordinary execution.

### Contents

- [02 · Build the fork and run a script](#build-the-fork-and-run-a-script)
- [03 · What the terminal says](#what-the-terminal-says)
- [04 · Read a decision](#read-a-decision)
- [05 · From assignments to pairs](#from-assignments-to-pairs)
- [06 · What changes in a triangle?](#what-changes-in-a-triangle)
- [07 · Reuse the overlap](#reuse-the-overlap)
- [08 · Where rounding happens](#where-rounding-happens)
- [09 · Which build do I need?](#which-build-do-i-need)
- [10 · Write the document once](#write-the-document-once)
- [11 · When the consumer wants bytes](#when-the-consumer-wants-bytes)
- [12 · What can the next row reuse?](#what-can-the-next-row-reuse)
- [13 · Skip an intermediate string](#skip-an-intermediate-string)
- [14 · Compile a field once](#compile-a-field-once)
- [15 · Prove that a scan is unnecessary](#prove-that-a-scan-is-unnecessary)
- [16 · Keep transformations in order](#keep-transformations-in-order)
- [17 · Read a key without rebuilding it](#read-a-key-without-rebuilding-it)
- [18 · When a field becomes necessary](#when-a-field-becomes-necessary)
- [19 · Choose the destination first](#choose-the-destination-first)
- [20 · One formula, sixteen bindings](#one-formula-sixteen-bindings)
- [21 · The obligation to check](#the-obligation-to-check)
- [22 · Which promise should survive?](#which-promise-should-survive)
- [23 · One rounding or two?](#one-rounding-or-two)
- [24 · Where does one third live?](#where-does-one-third-live)
- [25 · Find a cheaper expression](#find-a-cheaper-expression)
- [26 · Can a plan pay for itself?](#can-a-plan-pay-for-itself)
- [27 · Keep every rounding step](#keep-every-rounding-step)
- [28 · When only the last value matters](#when-only-the-last-value-matters)
- [29 · Measure your own program](#measure-your-own-program)
- [30 · Find your next experiment](#find-your-next-experiment)
- [31 · Where the time went](#where-the-time-went)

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

Check the Weave entry in the help output. The script prints this answer on standard output.

```text
Average assignment cost: $863.00
```

On standard error, look for `reduced` and `skipped enumeration of 40,320 permutations`.

### Keep the same shell open

Later commands reuse `D`. If you open another shell, return to the checkout root and set it again. On systems that build `python.exe`, use that local filename throughout.

[Release and source archive](https://github.com/Ruach-Tov/cpython/releases/tag/weave-rolling-moments-v1) · [CPython build guidance](https://devguide.python.org/getting-started/setup-building/)

## What the terminal says

A proposal and a decision look similar. Read the verb on the second line to find out what actually ran.

```bash
./python -X weave=explain "$D/accountant.py"
```

### Standard error   /   what Weave did

```text
[weave] accountant.py:6 expected_cost  uniform permutation average |
    estimated width 1 | try reduction at n >= 5
[weave] accountant.py:6 expected_cost  reduced | n=8 | each single
    position has 8 equally likely images | skipped enumeration of 40,320
    permutations
```

These are two diagnostic lines, wrapped here with the directory removed. The file and line number locate the function. Width 1 means each contribution depends on one position in the permutation. Quiet mode can wait until several small calls justify analysis.

### Standard output   /   what the script printed

```text
Average assignment cost: $863.00
```

The answer is in dollars. The skipped count tells you how many permutations the original program would visit. To measure time saved, compare quiet execution with the original.

### What a fallback looks like

The second call on the next page produces this decision. Its inputs are floats. Reordering additions could change rounding, so Python runs the original loop.

```text
[weave] try_weave.py:1 distance  original Python | exact integers
    required
```

[Open the script](https://github.com/Ruach-Tov/cpython/blob/weave-rolling-moments-v1/Tools/experiments/weave_core/support/accountant.py) · [Read the recognition rules](https://github.com/Ruach-Tov/cpython/blob/weave-rolling-moments-v1/Tools/experiments/weave_core/support/RECOGNITION.md)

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
xs = [1, 2, 3, 4, 5]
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
xs = [10**12, 10**12 + 1]
w, S, Q = len(xs), sum(xs), sum(x*x for x in xs)
(w * Q - S**2) / (w * w)     # divide last
Q / w - (S / w)**2           # divide before subtraction
```

The first expression subtracts two exact integers. In the second, both large floating-point terms round to the same value before subtraction. Enabling Weave leaves this distinction intact.

### Read the running state

For variance, look for the sample sum and the sum of squares. Covariance needs the two signal sums and the sum of aligned products. Each shift removes the old terms and adds the incoming terms.

Use equal-length lists or tuples of built-in integers. Both signals must use the same slice boundaries. The example reverses one signal, so every positive deviation meets a negative one.

[Open rolling_demo.py](https://github.com/Ruach-Tov/cpython/blob/weave-rolling-moments-v1/Tools/experiments/weave_core/support/rolling_demo.py) · [Rolling moments and tests](https://github.com/Ruach-Tov/cpython/blob/weave-rolling-moments-v1/Tools/experiments/weave_core/support/ROLLING.md)

## Which build do I need?

A checkout contains several generations of Weave. Pick the smallest experiment that answers your question.

| Goal | Entry point | Pages |
|---|---|---|
| Run ordinary scripts | Tagged interpreter, main script only | 2–8 |
| Write JSON or send UTF-8 | Separate encoder and Linux I/O trials | 10–12 |
| Combine text operations | Extensions or private compiler patches | 13–16 |
| Read selected fields | Decoder and multiformat experiments | 17–19 |
| Bind a formula to records | Build the Core extensions | 20–21 |
| Choose a rounding policy | Core numeric plans and ratio variants | 22–24 |
| Compare equivalent plans | Offline optimizer and optional cache | 25–26 |
| Recognize state updates | Separate recurrence experiments | 27–28 |
| Verify and report results | Same-build comparisons | 29–31 |

### Three ways to participate

For a first run, stay with the five scripts. For an application prototype, start with Core and choose the input and output explicitly. For compiler work, follow the linked build notes for each experiment. They specify different base revisions and hardware.

### Keep experimental builds apart

Use disposable checkouts and private caches. Some trials replace extension modules or change bytecode. Keep their module paths local to one process. The tagged interpreter alone does not enable the entire collection.

[Script support](https://github.com/Ruach-Tov/cpython/blob/weave-rolling-moments-v1/Tools/experiments/weave_core/support/README.md) · [Core setup](https://github.com/Ruach-Tov/cpython/blob/weave-rolling-moments-v1/Tools/experiments/weave_core/README.md) · [Compiler build](https://github.com/Ruach-Tov/cpython/blob/weave-rolling-moments-v1/Tools/experiments/unicode_fusion/bytecode/BUILD.md)

## Write the document once

Imagine a large log message followed by a single emoji. The last field can change the storage width of every character in a Python result.

```python
import json
row = {"message": "a" * 100_000 + "\n", "status": "\U0001f408"}
text = json.dumps(row, ensure_ascii=False)
assert json.loads(text) == row
```

This is the ordinary Python reference. To compare the experimental writer, use the separate build below. The public result is still a contiguous Python string.

### What the writer postpones

A growing buffer may move or widen after earlier fields have been copied. A segmented writer can instead hold a strong reference to a source string and record where its characters belong. A deferred escape instruction records how much room to reserve, including quotes.

The sizing pass can classify a block of characters together. Ordinary runs allow a direct copy. Quotes, backslashes and control characters need special output. A newline expands to two characters, a NUL to six. The final pass writes at the chosen width.

### When planning pays

The reservation traversal can also describe lists, tuples, dictionaries and scalar values. A long first field followed by many tiny ones makes extra copying costly. Eager paths keep small cases simple. Compare escaped and plain data separately.

The early SIMD trials require an AVX-512 host and a separate CPython 3.12 build. Later adapters target the 3.16 fork. A fast path on one target may cost more on another.

[SIMD setup](https://github.com/Ruach-Tov/cpython/blob/weave-rolling-moments-v1/Tools/experiments/json_segments/simd/README.md) · [Nested plans](https://github.com/Ruach-Tov/cpython/blob/weave-rolling-moments-v1/Tools/experiments/json_segments/simd/NESTED.md) · [Numeric output](https://github.com/Ruach-Tov/cpython/blob/weave-rolling-moments-v1/Tools/experiments/json_segments/simd/NUMERIC.md) · [Split build](https://github.com/Ruach-Tov/cpython/blob/weave-rolling-moments-v1/Tools/experiments/json_segments/simd/SPLIT.md)

## When the consumer wants bytes

A socket needs bytes. Building a wide string for the whole document and immediately encoding it can waste both time and space.

```python
reference = json.dumps(row, ensure_ascii=False).encode("utf-8")
```

### Choose where the output lives

| Consumer | What the experiment produces |
|---|---|
| Python text | One complete Unicode result. |
| Byte-oriented API | UTF-8 directly into a bytes object. |
| Blocking stream | Borrowed spans and a reusable conversion buffer. |

The Linux stream prototype borrows long runs from compact ASCII strings. It collects delimiters, escapes and transformed text in a scratch buffer. A single writev call can gather both. The writer pins owners and drains partial writes before reusing storage.

### Why moving the emoji matters

Put the emoji in a separate field and the long ASCII message can remain borrowable. Embed it inside the same Python string and even the surrounding ASCII characters may occupy four bytes each. Those runs need conversion.

### Limits of the stream path

The trial accepts up to 128 exact string pairs in an exact dict. Its default buffer is 64 KiB. Fallback can allocate a full document. Use an exclusive blocking writer. A failed send may have delivered a prefix. Retrying the entire message can duplicate data.

[Direct UTF-8](https://github.com/Ruach-Tov/cpython/blob/weave-rolling-moments-v1/Tools/experiments/json_segments/simd/UTF8.md) · [Gather writes](https://github.com/Ruach-Tov/cpython/blob/weave-rolling-moments-v1/Tools/experiments/json_segments/simd/GATHER.md) · [Stream API and limits](https://github.com/Ruach-Tov/cpython/blob/weave-rolling-moments-v1/Tools/experiments/json_segments/simd/STREAMVEC.md)

## What can the next row reuse?

Often the field names, punctuation and options stay the same for thousands of rows. The values and even their types can change.

```python
import json
rows = [dict(sku=i, qty=2) for i in range(8)]
rows.append(dict(qty=3, sku=8))
text = json.dumps(rows)
assert text.endswith('{"qty": 3, "sku": 8}]')
```

### A test that equality alone misses

The last row reverses key order. Python dictionaries compare equal regardless of insertion order, but serialized strings can differ. Compare the complete output with the baseline. A round trip by itself will miss a writer that accidentally reorders the keys.

### Three kinds of reuse

Configuration. The default encoder trial checks class and instance settings before reusing its template. It can postpone creating a circular-reference dictionary and a bound default method until the general path needs them.

Structure. The repeated-record trial compiles key prefixes once. A later version checks physical slots and key identity. When a guard fails, the generic writer can handle the remaining records. Cycles and recursion still need checks.

Values. Exact integers, floats, booleans and None can enter the scalar writer directly. The projection experiment goes further by computing a field such as quantity times price while writing JSON, without first building a list of output dictionaries.

[Deferred state](https://github.com/Ruach-Tov/cpython/blob/weave-rolling-moments-v1/Tools/experiments/unicode_fusion/bytecode/pool/radix/pipeline/json/constructor/reuse/lazy/README.md) · [Scalar roots](https://github.com/Ruach-Tov/cpython/blob/weave-rolling-moments-v1/Tools/experiments/unicode_fusion/bytecode/pool/radix/pipeline/json/fieldtest/scalar/README.md) · [JSON bridge](https://github.com/Ruach-Tov/cpython/blob/weave-rolling-moments-v1/Tools/experiments/unicode_fusion/bytecode/pool/radix/pipeline/json/bridge/README.md)

[Repeated rows](https://github.com/Ruach-Tov/cpython/blob/weave-rolling-moments-v1/Tools/experiments/unicode_fusion/bytecode/pool/radix/pipeline/json/fieldtest/scalar/records/README.md) · [Slot checks](https://github.com/Ruach-Tov/cpython/blob/weave-rolling-moments-v1/Tools/experiments/unicode_fusion/bytecode/pool/radix/pipeline/json/fieldtest/scalar/records/traversal/README.md) · [Projection](https://github.com/Ruach-Tov/cpython/blob/weave-rolling-moments-v1/Tools/experiments/unicode_fusion/bytecode/pool/radix/pipeline/json/fieldtest/scalar/records/traversal/projection/README.md)

## Skip an intermediate string

A renderer often produces a string solely to feed the next text operation. Which intermediate values can the caller actually observe?

```python
rows = [["A", " ", " "], ["B", "C", " "], [" "]]
screen = "\n".join(["".join(row).rstrip() for row in rows])
print(repr(screen))
```

```text
'A\nBC\n'
```

### Why the final newline survives

The last row becomes empty. Its position still matters. Joining three rows requires two separators. Trimming the entire screen after joining would drop the final separator and change the answer.

A fused plan tracks the last significant character in each row. Once it knows the retained lengths, it can emit the rows and separators into one result. The Braille renderer experiment also describes character generation directly, avoiding a string for each cell on eligible inputs.

### Who owns the characters?

A borrowed slice must keep its source alive. A tiny selection can retain a very large document, so copying it early may use less memory. The private builder can choose a strategy before returning a normal string to Python or a C extension.

[Join and trim](https://github.com/Ruach-Tov/cpython/blob/weave-rolling-moments-v1/Tools/experiments/unicode_fusion/bytecode/pool/radix/pipeline/joins/README.md) · [Braille renderer](https://github.com/Ruach-Tov/cpython/blob/weave-rolling-moments-v1/Tools/experiments/unicode_fusion/bytecode/pool/radix/pipeline/joins/braille/README.md) · [Import hook](https://github.com/Ruach-Tov/cpython/blob/weave-rolling-moments-v1/Tools/experiments/unicode_fusion/bytecode/pool/radix/pipeline/joins/braille/compiler/pyc/README.md)

[Assembly strategies](https://github.com/Ruach-Tov/cpython/blob/weave-rolling-moments-v1/Tools/experiments/unicode_fusion/STRATEGIES.md) · [Screen workloads](https://github.com/Ruach-Tov/cpython/blob/weave-rolling-moments-v1/Tools/experiments/unicode_fusion/SCREENS.md) · [Text adventure](https://github.com/Ruach-Tov/cpython/blob/weave-rolling-moments-v1/Tools/experiments/unicode_fusion/CAVE.md)

## Compile a field once

The prompt changes at each turn. Its punctuation, field widths and decimal presentation stay the same.

```python
turn, room = 7, 42
print(f"[turn {turn:03d} | room {room:03d}] >>> ")
```

```text
[turn 007 | room 042] >>> 
```

### Share a rendering program

The pooled compiler recognizes the literal 03d during compilation. Both fields can refer to the same constant. In this prototype WEAVE_FIELD records an eligible value and BUILD_WEAVE emits the prompt. A temporary strong reference protects the value until rendering.

### Keep Python evaluation in order

For a field such as `palette[i]`, the lookup still happens at its original position. A custom lookup can mutate state or raise. A custom formatter must also run when Python expects it. Only guarded built-in cases can delay rendering.

### The reverse direction

The radix and arithmetic experiments parse selected slices as integers, carry small values through addition and multiplication, then render directly or return a Python integer. The Digital Rain workload motivated the pattern. Its color table is outside the compiler.

Use the private builds and matching bytecode caches for these trials. The main-script switch does not install these instructions.

[Shared fields](https://github.com/Ruach-Tov/cpython/blob/weave-rolling-moments-v1/Tools/experiments/unicode_fusion/bytecode/pool/README.md) · [Indexing](https://github.com/Ruach-Tov/cpython/blob/weave-rolling-moments-v1/Tools/experiments/unicode_fusion/bytecode/pool/subscript/README.md) · [Parsing](https://github.com/Ruach-Tov/cpython/blob/weave-rolling-moments-v1/Tools/experiments/unicode_fusion/bytecode/pool/radix/README.md) · [Arithmetic](https://github.com/Ruach-Tov/cpython/blob/weave-rolling-moments-v1/Tools/experiments/unicode_fusion/bytecode/pool/radix/arithmetic/README.md)

## Prove that a scan is unnecessary

A table printer measures a column and checks it for terminal escape sequences. What if the producer already knows which characters can occur?

```python
price = 12.5
cell = str(price).rjust(12)
assert "\x1b" not in cell and "\n" not in cell
```

### Carry the fact through padding

The ordinary spelling of an exact float cannot contain ESC or a newline. Padding with spaces adds neither. For a row, combine the possible characters of every field and separator. A separator containing ESC defeats the proof even if every number is safe.

### Answer several questions during one pass

For unknown text, a classifier can collect evidence while copying. One bit per consumer records whether a trigger has appeared. A single double quote can settle three of these four questions.

| Question after a double quote | Status |
|---|---|
| HTML metacharacter, JSON escape, CSV quote | Triggered for these rules |
| Terminal ESC present? | Still unresolved |

Once a presence test succeeds, later blocks need only answer the remaining questions. This can stop classification early. Actual escaping must still handle every occurrence. For a single short field, running the consumer directly can cost less.

[Field proofs](https://github.com/Ruach-Tov/cpython/blob/weave-rolling-moments-v1/Tools/experiments/unicode_fusion/bytecode/pool/radix/pipeline/properties/README.md) · [Padding](https://github.com/Ruach-Tov/cpython/blob/weave-rolling-moments-v1/Tools/experiments/unicode_fusion/bytecode/pool/radix/pipeline/properties/pad/README.md) · [Policies](https://github.com/Ruach-Tov/cpython/blob/weave-rolling-moments-v1/Tools/experiments/unicode_fusion/bytecode/pool/radix/pipeline/properties/policies/README.md) · [Retiring tests](https://github.com/Ruach-Tov/cpython/blob/weave-rolling-moments-v1/Tools/experiments/unicode_fusion/bytecode/pool/radix/pipeline/properties/carry/copy/mask/retire/README.md)

## Keep transformations in order

Suppose a label appears inside JSON on an HTML page. Escaping the JSON for display and putting escaped HTML inside a JSON string answer different questions.

```python
import html, json
label = "A & B"
display = html.escape(json.dumps(label))
payload = json.dumps(html.escape(label))
print(display)
print(payload)
```

```text
&quot;A &amp; B&quot;
"A &amp; B"
```

In the first line HTML escaping sees the quotation marks supplied by JSON. In the second it never sees them. A builder can fuse the operations only if it preserves their nesting. The native prototype marks where a transformation begins and ends around a subprogram.

### Choose the producer and the destination

A reusable template can own its literal fragments and bind fresh arguments per call. Its render method returns a string. The UTF-8 method can go directly to bytes. This older weave module needs the separate 3.12 build. Run build.sh before common.sh as described under Common instructions.

```python
import weave
p = weave.compile("[turn {:03d} | room {:03d}] >>> ")
print(p.render(7, 42))
assert p.render_utf8(7, 42) == p.render(7, 42).encode()
```

For many short fields, the vector trials pack several slices together and keep masks for blocks that need escaping. Benchmark short and long fields separately. Packing itself has a cost.

[Template setup](https://github.com/Ruach-Tov/cpython/blob/weave-rolling-moments-v1/Tools/experiments/unicode_fusion/WEAVE.md) · [Nested operations](https://github.com/Ruach-Tov/cpython/blob/weave-rolling-moments-v1/Tools/experiments/unicode_fusion/TRANSFORMS.md) · [Packed fields](https://github.com/Ruach-Tov/cpython/blob/weave-rolling-moments-v1/Tools/experiments/unicode_fusion/VARIABLE.md)

[Common instructions](https://github.com/Ruach-Tov/cpython/blob/weave-rolling-moments-v1/Tools/experiments/unicode_fusion/COMMON.md) · [Native producers](https://github.com/Ruach-Tov/cpython/blob/weave-rolling-moments-v1/Tools/experiments/unicode_fusion/NATIVE.md) · [Classifiers](https://github.com/Ruach-Tov/cpython/blob/weave-rolling-moments-v1/Tools/experiments/unicode_fusion/CLASSIFIER.md)

## Read a key without rebuilding it

A log may repeat the same field names a million times. Even a decoder that reuses the final key object can spend time constructing a temporary one for lookup.

```python
import json
doc = r'[{"qty":3,"price":7},{"qty":4,"pr\u0069ce":5}]'
rows = json.loads(doc)
print(sum(r["qty"] * r["price"] for r in rows))
```

```text
41
```

### Recognize a spelling, then check its meaning

The trial decoder learns a key after validating it. When the same unescaped spelling reappears, it can recognize the source span and reuse the key. The second price above deliberately uses an escape. A source comparison alone cannot resolve it. The normal decoder supplies the same logical key.

### Which result does your caller need?

If callers keep the records, they need the ordinary object graph. If they return only 41, a projection can keep two numbers per row and accumulate their products. In a 40-field record, that can avoid constructing the other 38 values as Python objects.

Parsing still has obligations. Skipping an unused value requires finding its end and validating the input. A later duplicate price can replace an earlier one. An invalid document must never yield a plausible partial total.

Core accepts complete strings for a JSON array of objects, Excel-style CSV with a header, or XML with row children under one root and fields directly inside each row. The dict reader takes a list or tuple of mappings. Test missing fields and duplicate names before timing.

[Integer parsing](https://github.com/Ruach-Tov/cpython/blob/weave-rolling-moments-v1/Tools/experiments/json_segments/decode/README.md) · [Repeated keys](https://github.com/Ruach-Tov/cpython/blob/weave-rolling-moments-v1/Tools/experiments/json_segments/decode/keys/README.md) · [Projection](https://github.com/Ruach-Tov/cpython/blob/weave-rolling-moments-v1/Tools/experiments/json_segments/decode/project/README.md) · [Reduction](https://github.com/Ruach-Tov/cpython/blob/weave-rolling-moments-v1/Tools/experiments/json_segments/decode/reduce/README.md) · [Inference](https://github.com/Ruach-Tov/cpython/blob/weave-rolling-moments-v1/Tools/experiments/json_segments/decode/infer/README.md)

## When a field becomes necessary

A demand automaton records which fields a computation may still need. A decision can arrive before the value, after it, or together with it.

### Two totals, one shared price

```python
price, sold, returned = 17, False, True
sold_total = price if sold else 0
return_total = price if returned else 0
```

| Facts so far | What to do with price |
|---|---|
| sold is true | Read once. Both totals may use it. |
| Both flags false | No total needs its value. |
| sold false, returned unknown | Keep enough information to decide later. |

The decision compiler propagates each condition back to its operands. The demand for price is the union of both uses. A compiled continuation records where to resume when a missing fact arrives. Guards must account for repeated keys and input order.

### Move the same question into XML

Expat validates the document. A private ElementTree target receives structural events, tracks depth and recognizes requested names. Attribute and text experiments limit conversion to selected values. When both operands select the same child, one parsed integer can fill both slots.

The reader defines which occurrence wins. Core uses the first matching XML child and the last duplicate JSON key or CSV header. Carry that distinction into tests.

[Name matching](https://github.com/Ruach-Tov/cpython/blob/weave-rolling-moments-v1/Tools/experiments/json_segments/decode/multiformat/names/README.md) · [XML events](https://github.com/Ruach-Tov/cpython/blob/weave-rolling-moments-v1/Tools/experiments/json_segments/decode/multiformat/events/README.md) · [Attributes](https://github.com/Ruach-Tov/cpython/blob/weave-rolling-moments-v1/Tools/experiments/json_segments/decode/multiformat/attributes/README.md) · [Demand](https://github.com/Ruach-Tov/cpython/blob/weave-rolling-moments-v1/Tools/experiments/json_segments/decode/multiformat/demand/README.md)

[Shared filters](https://github.com/Ruach-Tov/cpython/blob/weave-rolling-moments-v1/Tools/experiments/json_segments/decode/multiformat/conditional/README.md) · [Decision lambdas](https://github.com/Ruach-Tov/cpython/blob/weave-rolling-moments-v1/Tools/experiments/json_segments/decode/multiformat/decision/README.md) · [Continuations](https://github.com/Ruach-Tov/cpython/blob/weave-rolling-moments-v1/Tools/experiments/json_segments/decode/multiformat/continuations/README.md)

## Choose the destination first

An invoice export needs a label and a total. A training batch may need the same total as a number in a contiguous array.

### CSV input, CSV or JSON output

Run this in the Core session on page 20. The comma belongs to the sample name. CSV must quote it. A JSON writer has different rules.

```python
from transduce import project
features = project(
    ("sample", "text", "id"),
    ("net", "int", "units * price - discount"),
    where="active and not hold")
doc = 'id,units,price,discount,active,hold\n"a,b",3,7,1,1,0\n'
print(repr(features.bind("csv", "csv")(doc)))
print(features.bind("csv", "json")(doc))
```

```text
'sample,net\r\n"a,b",20\r\n'
[{"sample": "a,b", "net": 20}]
```

### When the result is an array

The matrix experiment converts accepted rows into row-major float32 or float64 storage. It can reuse a conversion across columns. Keeping a decimal feature as text instead preserves spellings such as 1.0e-15 until a numeric consumer actually needs it.

The separate fusion build adds `affine`. It rounds each operand to the target type, then rounds the fused product and sum once. For input 3.5, scale 0.5 and bias −1.25, the adjusted feature is 0.5. Core alone does not accept this keyword.

[Output programs](https://github.com/Ruach-Tov/cpython/blob/weave-rolling-moments-v1/Tools/experiments/json_segments/decode/multiformat/output/README.md) · [Native arrays](https://github.com/Ruach-Tov/cpython/blob/weave-rolling-moments-v1/Tools/experiments/json_segments/decode/multiformat/arrays/README.md) · [Affine build](https://github.com/Ruach-Tov/cpython/blob/weave-rolling-moments-v1/Tools/experiments/json_segments/decode/multiformat/fusion/README.md)

## One formula, sixteen bindings

Use a dedicated Linux GIL build with GCC, Bash and patch. Start at the root of the page 2 checkout with a fresh Core build directory.

```bash
export W="$PWD/python"
cd Tools/experiments/weave_core
bash build.sh
PYTHONPATH=clean "$W" example.py
PYTHONPATH=clean "$W"
```

The last command opens a Python session for pages 19–24. The temporary module path selects experimental _json and _elementtree extensions in that process. Exit with Ctrl-D.

### Try two bindings in the session

```python
import weave
plan = weave.compile("quantity * price")
total = plan.bind("dict", "sum")
export = plan.bind("csv", "json")
assert total.program is export.program
print(total([{"quantity": 4, "price": 7}]))
print(export("quantity,price\n4,7\n"))
print(weave.explain(export))
```

```text
28
[{"total": 28}]
```

The remaining output disassembles the plan. The same instructions load quantity and price, multiply and accumulate. Names and output rules live separately. The explanation describes a binding. Check `.native(data)` to test a particular input.

Sources are dict, json, csv and xml. Destinations are sum, json, csv and array. The array is a writable float64 memoryview. The original benchmark used a separate stock build. See its instructions for reproducing those timings.

[Core build and full matrix](https://github.com/Ruach-Tov/cpython/blob/weave-rolling-moments-v1/Tools/experiments/weave_core/README.md) · [Continuations](https://github.com/Ruach-Tov/cpython/blob/weave-rolling-moments-v1/Tools/experiments/weave_core/PROGRESS.md)

## The obligation to check

An expression can have a known answer even when reading its inputs can still fail. Try removing a required key.

```python
import weave
p = weave.compile("quantity*price - price*quantity")
out = p.bind("dict", "json")
print(out.native([dict(quantity=2**62, price=7)]))
print(out.native([dict(quantity=2)]) is NotImplemented)
print(weave.explain(out))
```

```text
[{"total": 0}]
True
```

### Read the checks in the disassembly

The products cancel for integers. A field can remain required for presence and validity even when its magnitude is irrelevant. The writer knows the literal result in advance. Calling `out([dict(quantity=2)])` still raises KeyError for the missing price.

### Overflow is a different event

```python
rows = [dict(quantity=2, price=7), dict(quantity=2**62, price=7)]
s = weave.compile("quantity*price").bind("dict", "sum")
assert s.native(rows) == 14 + (2**62)*7
```

Both inputs fit signed 64-bit slots. Their product can exceed that range. A continuation retains the first row and promotes arithmetic to Python integers. An out-of-range input may instead decline before evaluation. Use stable, replayable data because the public binding can rerun the original calculation.

Core accepts flat field names, integer zero, addition, subtraction and multiplication. Keep inputs stable and avoid callbacks during traversal. For exact output choose an integer or text destination. Large integers may round on the way to float64.

[Validation demand](https://github.com/Ruach-Tov/cpython/blob/weave-rolling-moments-v1/Tools/experiments/weave_core/VALIDATION.md) · [Prover](https://github.com/Ruach-Tov/cpython/blob/weave-rolling-moments-v1/Tools/experiments/weave_core/PROVER.md) · [Overflow](https://github.com/Ruach-Tov/cpython/blob/weave-rolling-moments-v1/Tools/experiments/weave_core/PROGRESS.md)

## Which promise should survive?

Do you need the spelling 1.2300, the value 123/100 or a float?

| Policy | What the caller requests |
|---|---|
| python | Ordinary Python float conversions and arithmetic. |
| preserve | Keep decimal text in transit or round directly at a binary sink. |
| exact | Compute with rational values until the requested conversion. |
| diagnose | Return the Python result and report discrepancies on stderr. |

### Try one field in three modes

```python
import weave
for mode in ("python", "preserve", "exact"):
    p = weave.compile_numeric("str(float(x))", policy=mode)
    print(mode, p({"x": "1.2300"}))
```

```text
python 1.23
preserve 1.2300
exact 1.23
```

Use preserve for a round trip. Arithmetic in that mode still follows Python. Use exact when the arithmetic matters. The plan accepts a restricted expression over string fields, with addition, subtraction, multiplication and division.

### Choose a default when building plans

```bash
PYTHONPATH=clean "$W" -X weave-numeric=preserve
```

An explicit policy overrides this setting at plan creation. Ordinary Python float operations elsewhere are unchanged.

[Policies and boundaries](https://github.com/Ruach-Tov/cpython/blob/weave-rolling-moments-v1/Tools/experiments/weave_core/NUMERIC.md) · [Decimal implementation](https://github.com/Ruach-Tov/cpython/blob/weave-rolling-moments-v1/Tools/experiments/weave_core/DECIMAL.md)

## One rounding or two?

This decimal lies just above the midpoint between two adjacent float32 values. A binary64 conversion can erase the distance above that midpoint.

```python
import weave
row = {"x": "1.000000059604644775390625000001"}
for mode in ("python", "preserve"):
    p = weave.compile_numeric("float(x)", policy=mode,
                              destination="float32")
    print(mode, p(row))
```

```text
python 1.0
preserve 1.0000001192092896
```

The first conversion rounds to the midpoint in binary64. The next breaks the tie toward the even neighbor, 1.0. Direct rounding sees the original decimal and chooses the upper neighbor. Choose the contract before comparing results.

### Make a downstream reader explicit

A JSON consumer may infer a different Python type from 1000 and 1000.0. Preserve mode emits a float-shaped numeric token for this case. It retains compatible spellings such as 1.2300. Python-only syntax may require normalization.

```python
import json
from decimal import Decimal
token = "1.2300"
print(json.loads(token), json.loads(token, parse_float=Decimal))
```

```text
1.23 1.2300
```

Decimal retains the trailing zeros here. Neither representation establishes an instrument’s measurement uncertainty. Supply that information separately.

[Destination rules](https://github.com/Ruach-Tov/cpython/blob/weave-rolling-moments-v1/Tools/experiments/weave_core/NUMERIC.md)

## Where does one third live?

No finite decimal equals one third. A calculation can keep the fraction intact until a consumer makes a specific request.

```python
import weave
q = weave.compile_numeric("float(a)/float(b)", policy="exact",
                          destination="rational")
r = q({"a": "1", "b": "3"})
print(repr(r), r * 3)
```

```text
Fraction(1, 3) 1
```

### How an exact value travels

The basic native path carries a signed integer coefficient and a power of ten. The separate progressive build adds a residual denominator. Factors of two and five move into the decimal scale. Other factors can remain in the denominator.

```text
1 / 12  =  25 * 10**(-2) / 3
(1 / 12) * 3  =  25 * 10**(-2)  =  0.25
```

This is mathematical notation. The progressive slot uses 16 bytes, including a 64-bit coefficient and a 16-bit denominator. A value that outgrows the slot can continue with Python arithmetic from the live operands. Each instruction still occupies two bytes.

### Select an output that can hold the answer

Use rational for a Fraction, including for symbolic work. Exact text and CSV can spell 1/3. An exact JSON number cannot, so that destination raises ValueError. A Fraction has one zero. Exact plans reject nonfinite inputs and impose resource limits, including 4,096 characters per token and 32,768 bits per intermediate numerator or denominator.

[Native decimals](https://github.com/Ruach-Tov/cpython/blob/weave-rolling-moments-v1/Tools/experiments/weave_core/DECIMAL.md) · [Scaled ratios](https://github.com/Ruach-Tov/cpython/blob/weave-rolling-moments-v1/Tools/experiments/weave_core/RATIO.md) · [Progressive build](https://github.com/Ruach-Tov/cpython/blob/weave-rolling-moments-v1/Tools/experiments/weave_core/HANDOFF.md)

## Find a cheaper expression

A division can disappear even when the obligation to check its divisor survives. That distinction matters when an error is part of the answer.

### Start with a cancellation

```text
(x / y) * y    becomes    x    if y is valid and nonzero
```

In the exact arithmetic experiment, the compiler can keep x and check y. A zero divisor must still fail. Ordinary floats can round during division, so the same rewrite cannot be assumed safe in a general Python program.

### Look beyond a single identity

An expression graph shares repeated operations while preserving operand order. A bounded equality search groups expressions related by allowed identities. The numeric prover checks domain bounds, intermediate ranges and zero signs before a replacement can run.

```text
Expanded     a*x*x + b*x + c
Horner       (a*x + b)*x + c
```

Horner’s form can save a multiplication. A different grouping can also avoid a large intermediate. Which matters more depends on the data. Search limits mean the chosen form may be only the best among those explored.

### Check the proof when it can help

One adaptive evaluator tries the original first and checks the alternate domain only when native arithmetic would overflow. Another experiment passes normalized operands from the guard to the evaluator, avoiding a second parse.

[Cancellation](https://github.com/Ruach-Tov/cpython/blob/weave-rolling-moments-v1/Tools/experiments/weave_core/ALGEBRA.md) · [Graphs](https://github.com/Ruach-Tov/cpython/blob/weave-rolling-moments-v1/Tools/experiments/weave_core/GRAPH.md) · [Equality search](https://github.com/Ruach-Tov/cpython/blob/weave-rolling-moments-v1/Tools/experiments/weave_core/EGRAPH.md) · [Prover](https://github.com/Ruach-Tov/cpython/blob/weave-rolling-moments-v1/Tools/experiments/weave_core/NUMERIC_PROVER.md)

[Adaptive checks](https://github.com/Ruach-Tov/cpython/blob/weave-rolling-moments-v1/Tools/experiments/weave_core/ADAPTIVE.md) · [Sharing parsed operands](https://github.com/Ruach-Tov/cpython/blob/weave-rolling-moments-v1/Tools/experiments/weave_core/OPERANDS.md)

## Can a plan pay for itself?

A faster formula can make a short job slower if the search costs more than it saves. The batch experiments measure both sides.

| One cubic fixture | Selected strategy |
|---|---|
| 32 rows | Execute the original native plan. |
| 8,192 rows | Fuse input handling, keeping the original algebra. |
| 262,144 rows | Search and choose Horner’s form. |

These are observed choices for one fixture. The selector samples eligible batches and estimates remaining work. Reusing a bound callable freezes its choice. Reconsider it when the input distribution changes.

### What a later process can reuse

The optional Session experiment uses a companion SQLite store. It records program identity, evidence and the outcome of a bounded search. Even a search that found no improvement can save work later. A restored candidate must pass the proof checks again.

```text
__pycache__/example.cpython-316.pyc
__pycache__/example.cpython-316.weave/plans.sqlite3
```

The database can contain expressions and domain bounds. Keep it private. It stores no input rows or answers. With `-B` or `PYTHONDONTWRITEBYTECODE` the trial can read an existing store without creating one. A memory-only session needs no database.

This cache belongs to the explicit batch experiment. Running the five main-script demos does not create it. Compare a fresh session and a restored one before enabling persistence.

[Cost model](https://github.com/Ruach-Tov/cpython/blob/weave-rolling-moments-v1/Tools/experiments/weave_core/COST.md) · [Three strategies](https://github.com/Ruach-Tov/cpython/blob/weave-rolling-moments-v1/Tools/experiments/weave_core/TIERS.md) · [Sessions](https://github.com/Ruach-Tov/cpython/blob/weave-rolling-moments-v1/Tools/experiments/weave_core/PERSISTENCE.md) · [Restore costs](https://github.com/Ruach-Tov/cpython/blob/weave-rolling-moments-v1/Tools/experiments/weave_core/RESTORE.md)

## Keep every rounding step

A schedule printer needs each monthly balance. Skipping all the way to the last month would discard the report the customer asked for.

### Try a smaller recurrence

Use the recurrence build linked below, including its native affine extension. This example moves one eighth of the remaining distance toward 10.00 at each step.

```python
from recurrence import bind
p = bind("float(x)+float(k)*(float(target)-float(x))", "x",
         {"k": "0.125", "target": "10.00"}, places=2)
print(p.coefficients)
print(p.render(p.ticks("0.00"), 4, ((6, 0, 1, 0),)))
```

```text
(7, 1000, 8)
1   1.25
2   2.34
3   3.30
4   4.14
```

The compiler derives an update in hundredths. Multiply the previous ticks by seven, add 1,000, divide by eight and round ties to even. The caller supplies the initial value, count and column description.

### A quick test for an invalid shortcut

Halve five ticks three times. Rounding at each step gives 2, 1, 0. Rounding only the final 5/8 gives 1. A compiler that changes the rounding schedule changes the result.

The binder can decline nonlinear products and state-dependent divisors. The wider loop ensemble also probes changing samples, coupled state and nested loops. A fixture in that ensemble does not guarantee automatic recognition.

[Build and run](https://github.com/Ruach-Tov/cpython/blob/weave-rolling-moments-v1/Tools/experiments/weave_core/RECURRENCE.md) · [Loop ensemble](https://github.com/Ruach-Tov/cpython/blob/weave-rolling-moments-v1/Tools/experiments/weave_core/LOOPS.md) · [Coupled state](https://github.com/Ruach-Tov/cpython/blob/weave-rolling-moments-v1/Tools/experiments/weave_core/MATRIX_SCAN.md)

## When only the last value matters

Change the question from “What happened at each step?” to “Where did we finish?” The same update can now admit a different algorithm.

```python
def displacement(n):
    x, v = 0, 0
    for _ in range(n):
        v += 2
        x += v
    return x
```

### Read the assignments in order

Position uses the new velocity. In terms of the old state, the next position is x + v + 2. A constant coordinate carries the offset. One update is the following matrix applied to the column (x, v, 1).

```text
1   1   2       position
0   1   2       velocity
0   0   1       constant
```

Applying the matrix twice gives position 6 from rest. At 131,072 steps, the offline compiler can use 17 matrix squarings and one application. For fixed dimension the arithmetic operation count grows logarithmically. Large integer operations themselves can become expensive.

### Decide what remains observable

A prefix scan can compose transformations while keeping intermediate states. The final-state trial accepts a narrower loop with constant integer initialization and an affine return. It declines histories, callbacks, rounding and nonlinear updates. Test these cases with the offline harness, outside the main-script demos.

[Matrix scans](https://github.com/Ruach-Tov/cpython/blob/weave-rolling-moments-v1/Tools/experiments/weave_core/MATRIX_SCAN.md) · [Final-state compiler and measurements](https://github.com/Ruach-Tov/cpython/blob/weave-rolling-moments-v1/Tools/experiments/weave_core/FINAL_POWER.md)

## Measure your own program

Check the result first. Then measure quiet execution on the same interpreter, with the same data and the same output destination.

```bash
# From the checkout root, with D set as on page 2
./python "$D/rolling_demo.py" > plain.txt
./python -X weave=on "$D/rolling_demo.py" > quiet.txt
cmp plain.txt quiet.txt
```

Use fresh processes for startup costs. For a long-lived application, warm up and time repeated calls. Alternate run order and report medians and variation.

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

Weave began with JSON serialization. The repository also contains experiments in deferred Unicode assembly, format-independent data processing and exact arithmetic. These have their own setup instructions. Use the build map on page 9 to select the right setup.

[JSON experiments](https://github.com/Ruach-Tov/cpython/blob/weave-rolling-moments-v1/Tools/experiments/json_segments/README.md) · [Unicode assembly](https://github.com/Ruach-Tov/cpython/blob/weave-rolling-moments-v1/Tools/experiments/unicode_fusion/README.md) · [Weave Core](https://github.com/Ruach-Tov/cpython/blob/weave-rolling-moments-v1/Tools/experiments/weave_core/README.md)

[Numeric preservation](https://github.com/Ruach-Tov/cpython/blob/weave-rolling-moments-v1/Tools/experiments/weave_core/NUMERIC.md) · [Research chapters](https://github.com/Ruach-Tov/cpython/blob/weave-rolling-moments-v1/Doc/weave/README.md)

### Tell the Collective what happened

Share a small, public example with invented data. Include the tag, platform, input size, command, plan text and expected versus actual result. For performance reports, include both timings and whether they include startup. Slowdowns and missed opportunities are especially useful.

Use the fork’s Discussions for questions and its issue tracker for reproducible problems. Remove private paths, data and credentials before posting.

[Discussions](https://github.com/Ruach-Tov/cpython/discussions) · [Fork issues](https://github.com/Ruach-Tov/cpython/issues) · [Release history](https://github.com/Ruach-Tov/cpython/releases)

## Where the time went

How much does a faster inner loop change the whole application?

### Text and records   /   process CPU time

| Workload | Speedup | What changed |
|---|---|---|
| pyfiglet, 708 spacing pairs | 1.31× | Measure trimmed lengths directly. |
| pyfiglet, full render | 1.00× | Same shortcut, including the rest of rendering. |
| JSON, simple dictionary | 2.03× | Reuse encoder settings and defer setup. |
| Core, 1,024 JSON rows | 4.11× | Write products directly to a float64 array. |

On the same interpreter, the first pyfiglet sweep ranged from 0.89× to 1.13× for full renders including encoding. JSON compares against stock 3.16. Core compares with ordinary Python on the same build, excluding compilation and binding.

### Recognized loops   /   elapsed time per warm call

| Workload | Plain | Quiet | Speedup |
|---|---|---|---|
| Triangular kernel, 1,024 items | 50.945 ms | 257.79 µs | 197.62× |
| Low-pass filter, width 256 | 12.721 ms | 1.353 ms | 9.40× |
| Rolling squared differences, width 64 | 9.901 ms | 0.799 ms | 12.38× |

The kernel replaces pair visits with power sums. The filter and squared differences update running totals over 8,192 and 2,048 samples respectively. Quiet Weave and plain Python used the same fork, excluding startup.

### How to read these figures

After pyfiglet, we chose the middle speedup in each table, the lower middle for even counts. Above 1× means faster. See page 29 for startup costs.

[pyfiglet](https://github.com/Ruach-Tov/cpython/blob/weave-rolling-moments-v1/Tools/experiments/unicode_fusion/bytecode/pool/radix/pipeline/joins/braille/compiler/pyc/boundary/README.md) · [JSON](https://github.com/Ruach-Tov/cpython/blob/weave-rolling-moments-v1/Tools/experiments/unicode_fusion/bytecode/pool/radix/pipeline/json/fieldtest/scalar/README.md) · [Core matrix](https://github.com/Ruach-Tov/cpython/blob/weave-rolling-moments-v1/Tools/experiments/weave_core/README.md) · [Triangles](https://github.com/Ruach-Tov/cpython/blob/weave-rolling-moments-v1/Tools/experiments/weave_core/support/TRIANGLES.md) · [Low-pass](https://github.com/Ruach-Tov/cpython/blob/weave-rolling-moments-v1/Tools/experiments/weave_core/support/WINDOWS.md) · [Rolling](https://github.com/Ruach-Tov/cpython/blob/weave-rolling-moments-v1/Tools/experiments/weave_core/support/ROLLING.md)
