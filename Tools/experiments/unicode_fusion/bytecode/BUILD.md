# Reproducing the compiler experiment

Use separate disposable trees and caches. The patch introduces private bytecode
with magic 53709. Never install these interpreters or exchange their cache
files with another build. The compiler changes are confined to the patches.
The harness lives in the checkout containing this document.

## Build

Use the GIL build on Linux x86-64, a C compiler, Python 3.13 for regeneration
and the usual CPython dependencies including ncurses, libffi, zlib and sqlite.
Start from the repository root. Use absolute paths for the variables below.

```sh
set -eu
lab="$PWD/Tools/experiments/unicode_fusion/bytecode"
work=$(mktemp -d)
for tree in fork trial relaxed; do
    git worktree add --detach "$work/$tree" weave-baseline-v1
    (
        cd "$work/$tree"
        if [ "$tree" != fork ]; then git apply "$lab/weave.patch"; fi
        if [ "$tree" = relaxed ]; then git apply "$lab/relaxed.patch"; fi
        ./configure --without-ensurepip CFLAGS="-O2 -g0"
        if [ "$tree" != fork ]; then make regen-cases PYTHON_FOR_REGEN=python3.13; fi
        make -j8
    )
done
export CONTROL="$work/fork/python" TRIAL="$work/trial/python" RELAXED="$work/relaxed/python"
```

The measured trees used GCC 14.2, CPython 3.16.0a2 from 061e71b, no PGO or
JIT and the default GIL. The sandbox initially configured with
--disable-test-modules. For validation, _testcapi and _testinternalcapi were
built separately from each tree's Modules/Setup.stdlib and copied into
its build library directory so isolated subprocesses could import them.
The ordinary configure commands above include test modules automatically.

## Check the compiler and interpreter

```sh
PYTHONMALLOC=debug "$TRIAL" -X dev "$lab/test_compiler.py"
WEAVE_EXTRA_REF=1 PYTHONMALLOC=debug "$RELAXED" -X dev "$lab/test_compiler.py"
for exe in "$CONTROL" "$TRIAL" "$RELAXED"; do
    "$exe" -I -m unittest test.test_fstring test.test_format test.test_dis \
       test.test_compile test.test_marshal test.test_ast test.test_code \
       test.test_opcodes test.test_peepholer test.test_scope test.test_unparse \
       test.test_monitoring
done
```

WEAVE_EXTRA_REF specifies the test oracle only. The two variants differ at
build time. For an additional check here, Python/ceval.c and Python/codegen.c
in the relaxed tree were compiled with -O1 -fsanitize=address,undefined
-fno-sanitize-recover=all -fno-omit-frame-pointer, then substituted for those
objects at the regular interpreter link with -no-pie and the sanitizer flags.
The focused tests used PYTHONMALLOC=malloc and ASAN_OPTIONS=detect_leaks=0.
This instruments the changed translation units, not the entire runtime.
Reference balance tests cover success, unwinding and a callback re-entering
the formatting code.

## Benchmark

Prepare the versions in [the ensemble requirements](../ensemble_requirements.txt)
and [Cave requirements](../cave_requirements.txt) in a separate directory on
PYTHONPATH. Use extensions built for this interpreter. The sandbox supplied
the pure Python modules from the previous suite, and rebuilt Pillow 13's
_imaging module from its source list with libImaging/Mode.c, HAVE_PROTOTYPES
and zlib for 3.16. Asciimatics imports Pillow even for the text-only Fire
renderer. Use a single-threaded process for the allocator probe. The stock
suite now imports the earlier private formatting extension only when that
extension's benchmark runs.

```sh
gcc -O2 -shared -fPIC -I"$work/fork" -I"$work/fork/Include" \
    "$lab/../ensemble_alloc.c" -o "$work/_requests.so"
export PYTHONPATH="$work:$lab/..:$PYTHONPATH"
export PYTHONHASHSEED=1
bash "$lab/run.sh" "$work/results"
export CACHES="$work/compare"
python3 "$lab/retention.py" >"$work/results/retention.csv"
python3 "$lab/retention.py" "$work/results/retention.csv" >"$work/results/retention-summary.csv"
```

The driver uses CPUs 1–5. Select available CPUs consistently on other hosts.
Keep the validation holdouts separate. The stock 3.12 shadow probe cannot
decode the 3.16 evaluator, so no lifetime figures are inferred from that probe.
The primary suite uses the guarded variant. The three-way comparison uses
the same compiled prompt shape for all 727 pairs with a second range of
newly allocated integer operands. Its outputs are Unicode without encoding.

To check the relaxed variant's batch allocations as well, run the following
and compare columns 1–4 to results/fork-memory.csv.

```sh
PYTHONPYCACHEPREFIX="$work/relaxed-cache" "$RELAXED" "$lab/measure.py" memory 1 >"$work/results/relaxed-memory.csv"
```
