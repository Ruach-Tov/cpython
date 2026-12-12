# JSON SIMD experiment v5

The default experimental build is **split.so**. GCC compiles the string encoder separately from the direct UTF-8 and blocking writev paths, then links them into one extension, core first, without LTO. This restores the inlining lost in the monolithic v4 build. See [measurements and controls](SPLIT.md), [UTF-8 output](UTF8.md) and [bounded streaming](SERIAL.md).

## Build and verify

Use a fresh scratch directory, Linux x86-64, GIL CPython 3.12.16 with internal headers and assertions enabled in the Python scripts, GCC, patch and libLLVM.so.19.1. Required CPU features include AVX-512 F, BW, VL, VBMI2, IFMA, DQ and CD, POPCNT and BMI2. There is no runtime CPU dispatch. These private compatibility extensions omit free-threaded locking and some error handling. Never install them. The interpreter and standard library remain unchanged.

Run from the checkout root with OLD pointing to a CPython 3.12.16 source tree. The git history must contain the baseline commit used below.

~~~sh
set -eu
repo=$(pwd)
work=$(mktemp -d)
cp -R Tools/experiments/json_segments/simd/. "$work/"
cp Tools/experiments/json_segments/build_compat.py "$work/"
git show a6245a8e7c7e04d9b78c5f63942d9e225b63c987:Modules/_json.c > "$work/parent.c"
cp "$OLD/Modules/_json.c" "$work/old.c"
cd "$work"
python3 build.py old.c parent.c "$repo/Modules/_json.c"
PYTHONMALLOC=debug python3 splitcheck.py
bash splitsan.sh
~~~

The default produces only one extension. It generates the intermediate sources in order, including the reservation helper recovered from json-simd-v2 under the distinct name reservationbuild.py. The older firstbuild.py filename now refers to the v4 stream generator. The optional sanitizer run instruments the extension and decimal emitter. The host and regpack.o remain uninstrumented and leak detection is disabled.

## Use in the scratch directory

~~~python
import json
from check import switch
from v5io import encoder, encode, send

obj = {"message": "hello", "cat": "🐈"}
expected = json.dumps(obj, ensure_ascii=False)
switch(encoder)  # Select the split encoder in this benchmark process.
assert json.dumps(obj, ensure_ascii=False) == expected
assert encode(obj) == expected.encode("utf-8")
# send(fd, obj, capacity=4198400)  # Exclusive blocking stream only.
~~~

Use v5io.encoder for new str benchmarks. The explicit byte and descriptor APIs use strict UTF-8, ensure_ascii=False and default separators. The bounded stream path accepts flat dictionaries of at most 128 exact string keys and values. It defaults to 64 KiB of scratch and accepts 1 KiB through 5 MiB. Unsupported documents fall back before any I/O and may require a full bytes allocation. Errors during I/O can leave a partial message on the stream. Do not replay blindly.

The clean v5 build matched the benchmarked split binary byte for byte on the test host. See [SPLIT.md](SPLIT.md) for timings, uncertainty and the 9.4% extension size increase over v4. Historical benchmark scripts select their original named binaries. For reproduction of the pre-v5 build.py stage, use the --v1 option below or check out the corresponding tag.

---

## Historical JSON SIMD experiment v1

This benchmark builds private encoder extensions from the deferred-escape branch using the sibling CPython 3.12.16 compatibility adapter. It leaves the interpreter build unchanged. Never install these extensions. They use a GIL-only shim and omit free-threaded locking and some error handling. No runtime CPU dispatch is provided.

## Reproduce

Use Linux x86-64 with AVX-512F/BW/VL/VBMI2, POPCNT and BMI2, a GIL build of CPython 3.12.16 with internal headers, GCC, patch, and libLLVM.so.19.1. Run from this repository root with OLD pointing to the CPython v3.12.16 source directory. The scratch copy keeps generated sources and binaries outside the checkout.

~~~sh
set -eu
repo=$(pwd)
work=$(mktemp -d)
cp -R Tools/experiments/json_segments/simd/. "$work/"
cp Tools/experiments/json_segments/build_compat.py "$work/"
git show a6245a8e7c7e04d9b78c5f63942d9e225b63c987:Modules/_json.c > "$work/parent.c"
cp "$OLD/Modules/_json.c" "$work/old.c"
cd "$work"
python3 build.py --v1 old.c parent.c "$repo/Modules/_json.c"
python3 verifyv.py
python3 chkpair.py vfuse again full lean limit
python3 fuzz_escape.py ./vfuse.so ./again.so ./full.so ./lean.so ./limit.so --count 500
python3 finalbench.py new312 regpack vfuse again full lean > finalv.jsonl
python3 memtrial.py again full lean limit > memoryv.jsonl
~~~

The generator applies emitter.patch to the adapted encoder and emits separate C files to isolate the effect of each policy. The benchmark checks exact output against the host serializer before shuffling variant order within each round. Inputs are constructed outside the timer. Timings cover json.dumps and destruction of its result. Trial arrays in JSONL use milliseconds per call.

## Variants

* new312 uses the fork baseline with the same compatibility adapter.
* regpack uses the LLVM IR register-compression kernel for deferred one-byte strings. The experimental builds set sizing and escape eligibility to zero. The clean segment threshold stays at 4096.
* vfuse counts short and hexadecimal escapes in 64-byte blocks and combines the clean check with sizing.
* again recomputes those masks during emission. Up to four hexadecimal escapes in a block are handled individually. Denser blocks use eight-way lookup and compression. The cutoff is experimental.
* full saves both masks in a per-call arena. limit only caches strings of at least 1024 characters and caps the arena at 16384 blocks.
* lean uses the same limits and retains one mask per block only for eligible strings without hexadecimal escapes.

## Observations

See medians.csv for the original results on one pinned logical CPU of an AMD EPYC 9V74 guest, GCC 14.2 -O3 and LLVM 19. The finalv case named none uses a four-digit index followed by randomly chosen letters a and newlines with no NUL. With 128 strings of length 4096 and ensure_ascii=False, the ratio of baseline to lean median was 46.87 over 21 rounds. This synthetic input is especially expensive for scalar dispatch. The ratio includes all changes since the fork baseline.

First, middle and last describe NUL position. Every256 and every32 specify spacing. Quarter samples a, x, NUL and newline uniformly. All uses NUL after the prefix. The memoryv suffix specifies input MiB. Caching both masks costs 16 bytes per 64 eligible bytes before capacity rounding and part metadata. On 16 MiB of randomized input it took 3.131 ms versus 3.023 ms for recomputation. Native interpreter, portability, peak memory and real application performance still need evaluation.

