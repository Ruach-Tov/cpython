# Why did 256 records regress after caching empty roots?

The [original comparison](EMPTY.md) changed both the code and the link order. cdecimalbuild.py links the decimal object first. emptybuild.py puts the encoder first. The root check runs once per document. None of the 768 nested empty fields uses the cached result.

## Fixed binary

A volatile switch in toggle.so enables the root check after parsing. Both arms use the same module and incur one volatile read. On CPUs 2 and 8 enabling the check changed record time by +0.1% [−0.6, +3.8] and +0.1% [−0.4, +0.7]. The empty dict positive control improved 9.6% and 10.2%. This estimates marginal work within the instrumented binary. It cannot measure compiler changes caused by adding the check.

## Fixed object code

On GCC 14.2 the recursive functions had identical disassembly after removing addresses, RIP-relative displacements and address comments. Module-relative offsets were as follows.

| Function | orig | cache | pad2688 |
|---|---:|---:|---:|
| np_visit | 0xd6d0 | 0xcc50 | 0xd6d0 |
| np_emit_leaf | 0xda00 | 0xcf80 | 0xda00 |
| np_emit | 0xe960 | 0xdee0 | 0xe960 |

orig reproduces the scalar cdecimal order. cache reproduces emptyfast. pad2688 links the same cache.o and dec.o with 2,688 bytes of unexecuted text before the encoder. This restores all three offsets in this build. It also moves other code and can affect data placement. This is a diagnostic, not a portable fix.

Median paired CPU time change on the 256-record case, 101 blocks per CPU. Positive means slower. The last column compares the two cached builds directly.

| Guest CPU | cache vs orig | pad2688 vs orig | pad2688 vs cache (95% interval) |
|---|---:|---:|---:|
| 2 | +3.3% | +0.7% | −2.6% [−2.9, −2.3] |
| 7 | +1.7% | +0.6% | −1.1% [−1.6, −0.9] |
| 8 | +2.6% | +0.6% | −1.9% [−2.5, −1.3] |

Layout explains much of the observed difference in these runs. The remaining fraction is unresolved. No performance counters establish a particular cache, alignment or branch predictor mechanism. Shorter runs were much noisier and sometimes reversed direction. The three vCPUs share a guest and do not establish cross-machine reproducibility.

## Other experiments

On the newer SIMD build (bothfast), vecfloat removes the root cache. It showed no consistent advantage on the records. early checks for empty containers before walking active ancestors. leafsimd also emits both delimiters directly. dictleaf only skips iteration of empty dictionaries. All keep the 16-bit plan unchanged.

On CPUs 7 and 8 leafsimd improved the target by 3.0% and 3.2% but slowed repeated empty lists by 4.2% and 4.6%. early slowed those lists by roughly 14%. dictleaf improved repeated empty dicts by 25.4% and 26.8%, with mixed results on records and slower empty tuples. These are whole-build comparisons subject to the same layout effects. No variant replaces the default. The four alternative builds passed the nested, mutation, empty-option and array checks including the existing subclass caveat. All three SIMD alternatives passed the numeric suite.

## Reproduce

Use the scratch builds through [VECTORWIDTH.md](VECTORWIDTH.md), including cnum.o from cdecimalbuild.py, on the same compatible hardware. Tested on shared AMD EPYC 9V74, GIL CPython 3.12.16. Adjust CPU numbers as needed. Confirm offsets with nm before interpreting padding on other builds.

    python3 recordbuild.py
    bash recordcheck.sh
    for c in 2 8; do
        CASES=records,root taskset -c $c python3 recordbench.py off on > guard$c.csv
    done
    for c in 2 7 8; do
        CASES=records,root taskset -c $c python3 recordbench.py cdecimal emptyfast before after leaf > order$c.csv
        CASES=records taskset -c $c python3 recordbench.py orig cache pad2688 pad3072 after > place$c.csv
        CASES=records taskset -c $c python3 recordbench.py orig pad2688 cache > repeatplace$c.csv
        BLOCKS=101 CASES=records taskset -c $c python3 recordbench.py orig cache pad2688 > longplace$c.csv
    done
    for c in 7 8; do
        taskset -c $c python3 recordbench.py bothfast vecfloat early leafsimd > compare$c.csv
        taskset -c $c python3 recordbench.py bothfast dictleaf > dictleaf$c.csv
    done
    python3 recordstats.py longplace?.csv
    python3 recordstats.py guard?.csv compare?.csv dictleaf?.csv

before reverses the original link order. after reverses the cache link order. Timings use thread CPU ns per dumps, with GC disabled, prebuilt inputs checked against stock, shuffled cyclic rotations balancing each position and a median per block. Default 31 blocks. recordstats.py reports paired median percentage changes versus the first variant unless a denominator is specified. Intervals resample blocks 2,000 times and cover local timing variation only. The CSV files contain block medians.
