# Segmented JSON writer experiment

The patch targets the C encoder in Ruach-Tov/cpython at a6245a8e7c7e04d9b78c5f63942d9e225b63c987. It preserves the str result of json.dumps. No public Python or C API was added.

* Unescaped exact strings of 4096 or more characters become eligible for segmentation on the second qualifying occurrence. The parts list owns references to deferred strings. Generated syntax stays in contiguous pieces.
* The last clean exact string of at least 128 characters is retained per call. Matching identity can skip rescanning. A branch-free ASCII check lets GCC vectorize the scan for different values.
* Flat arrays of at least 16 exact strings can instead reserve a contiguous lower bound from lengths and choose a character width up front. An escaped first ASCII sample can suppress this hint. The estimate excludes expansion from escaping.
* At finalization a unique writer-owned prefix of at least 64 Ki characters can grow with PyUnicode_Resize when it is the largest part and already wide enough. All other segmented cases use PyUnicode_Join. Input strings are never resized.

## Measurements

These are exploratory results on a Linux x86-64 guest reporting AMD EPYC 9V74, glibc 2.41. Both encoders used the same GCC -O3 compatibility build on CPython 3.12.16. This does not establish native 3.16 performance, free-threaded correctness, or upstream readiness. The shim substitutes the older writer, integer formatting and module scaffolding. It omits error notes and free-threaded locks. Only use it on the benchmark inputs.

Median wall time per document in ms, seven fresh processes per variant, alternating order after two warmups per process. Inputs are allocated before timing. Results in results.json include individual encoder trial timings. The four-worker values use batch wall time divided by aggregate document count.

| Case | Parent | Prototype |
| --- | ---: | ---: |
| 4096 characters then 32768 references to one 256-character string | 7.057 | 0.866 |
| Same shape with distinct short strings | 7.227 | 1.345 |
| 4096 distinct strings of 4096 characters | 12.569 | 1.880 |
| Nested records with those strings | 19.881 | 3.419 |
| 16 MiB repeated ASCII then emoji | 34.233 | 19.348 |
| Small object | 0.00197 | 0.00195 |
| 50000 small records | 19.607 | 20.455 |
| Strings ending in escaped newline | 18.494 | 20.157 |
| Four workers, distinct 4096-character strings | 5.398 | 1.028 |

The first unconditional split regressed the repeated short-tail case by 62%. Separate profiling of that version found a median 2.23 ms spent joining, 2079 minor faults and an 8519682-character tail copied into the final object. Avoiding that join removed the regression. The distinct short-tail case was near parity before vectorizing. These gains combine different optimizations.

The prefix experiment in reusebench compares vec312 (fresh join) with reuse312 (eligible prefix resize), before the escaped-sample adjustment. A 16 MiB prefix and 4 KiB suffix took 7.69 vs 6.21 ms. Two 8 MiB pieces took 2.58 vs 2.19 ms. The wide suffix and many-piece flat array are controls. No allocator can guarantee an in-place resize.

The co-runner streams 64 MiB copies on a fifth logical CPU. At 180 documents/s aggregate it achieved 12.15 GB/s alongside the parent and 11.66 alongside the prototype. At saturation the encoders delivered 191 vs 1103 documents/s while the co-runner fell from 11.69 to 4.80 GB/s. These are application copy rates. No memory-controller counters were available. There is no demonstrated contention reduction.

## Output without joining

bench_writev.py compares one write of a joined buffer, one write per fragment and bounded writev batches on a private Linux memfd. It checks partial writes with a simulated sink and verifies byte equality before timing. The compatibility-only fragments module returns the completed parts list right before joining. This avoids a full str but still retains the list and encodes individual fragments. The standalone dump_utf8 helper streams via Python iterencode. Use blocking, exclusively owned descriptors. Partial output can survive encoding or I/O errors. Do not mix buffered and direct writes.

For 8191 pieces (16822272 bytes), median of 21 rotations including encoding was 15.49 ms for str then UTF-8, 14.01 ms for joined bytes, 10.57 ms for separate writes, and 8.79 ms for eight writev calls. At 511 pieces separate writes narrowly beat writev. These numbers exclude disks and network protocols.

A transparent segmented str would need a compatibility design for Include/cpython/unicodeobject.h. PyUnicode_KIND and PyUnicode_DATA allow direct reads. A consumer may assume contiguous memory with no fallible conversion step. An explicit segmented value or a sink chosen before encoding can preserve that contract while enabling incremental UTF-8, hashing and output. Cross-boundary operations, stable buffer lifetimes, allocation failure and thread-safe materialization need separate tests.

## Reproduction

For native builds run the same benchmark script with both interpreters from a scratch directory. Also run the branch test suite. Run each script with --help for options.

~~~sh
./python -m test test_json
./python Tools/experiments/json_segments/bench_json_segments.py mixed mixed_distinct distinct nested escaped
./python Tools/experiments/json_segments/bench_json_segments.py distinct nested --workers 4
~~~

For the compatibility run start in an empty directory with the repository path in REPO and CPython 3.12.16 source in OLD. Use a matching interpreter with development headers. The shim depends on exact source positions in v3.12.16.

~~~sh
T="$REPO/Tools/experiments/json_segments"
git -C "$REPO" show a6245a8e7c7e04d9b78c5f63942d9e225b63c987:Modules/_json.c > parent.c
python3 "$T/build_compat.py" "$OLD/Modules/_json.c" parent.c "$REPO/Modules/_json.c"
python3 "$T/bench_json_segments.py" escaped prefix balanced mixed mixed_distinct distinct nested late small records --extensions ./new312.so ./final312.so
python3 "$T/bench_json_segments.py" distinct mixed_distinct nested --workers 4 --extensions ./new312.so ./final312.so
python3 "$T/contention.py" --rate 45 --extensions ./new312.so ./final312.so
python3 "$T/contention.py" --extensions ./new312.so ./final312.so
taskset -c 2 python3 "$T/bench_writev.py" --modules ./fragments.so ./final312.so
~~~
