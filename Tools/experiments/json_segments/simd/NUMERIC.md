# Deferred decimal formatting and homogeneous arrays

These experiments retain the 16-bit instruction format. They apply to the GIL-only AVX-512 compatibility build in NESTED.md. Run in a scratch directory with the previous builds from MEMORY.md. The float experiment additionally uses g++ 14.2 and libstdc++ floating-point std::to_chars. There is no new dependency in the CPython build itself.

    python3 numericbuild.py
    python3 numcontrol.py
    bash numcheck.sh
    bash numsanitize.sh
    python3 nummeasure.py > fresh.csv
    python3 nummeasure.py --control > control.csv
    python3 numreport.py control.csv
    python3 numrss.py > rss-numeric.csv

The patch applies to generated nested.c from json-simd-v2. numeric.h defines array eligibility and instruction names. numericrun.h and numericemit.h contain the sizing and output loops. decimal.cpp is an isolated experimental formatter. numcontrol.py builds the same formatter with v2's original staging policy.

## How to read the comparisons

* stock is CPython 3.12.16. v2 is the tagged recursive planner.
* float only changes float formatting. Sizing obtains shortest round-trip digits in a local buffer and counts the characters needed by Python's decimal layout. Emission recomputes the digits from the original double and writes to the destination. No retained decimal text or new compressed scalar encoding is required. The helper handles negative zero, special values and Python's exponent cutoffs. Disallowed nonfinite values still take the existing error path.
* array alone uses one instruction for an entire eligible list or tuple of exact integers with at most 64 magnitude bits, booleans or nulls. These kinds stay distinct. One preflight classifies the array. The same logic applies to inner arrays such as matrix rows. Run instructions begin at 16 elements, a provisional cutoff. Short and mixed inputs keep scalar plans.
* both combines the changes and also permits homogeneous float arrays. Adjacent identical float objects can reuse width and emitted digits. Wide output uses a local ASCII buffer before widening. Existing restrictions from NESTED.md still apply.
* staged is a control that converts each float once using the C++ helper and keeps the formatted bytes. This isolates the speed cost of recalculating digits. It is only included in numcontrol.csv.

## Measurements

numresults.csv and numcontrol.csv are separate runs on one pinned AMD EPYC 9V74 guest. Each row gives result size and median incremental tracemalloc peak in bytes (three separate calls), followed by median nanoseconds per json.dumps including disposal (17 shuffled rounds, tracing off). Each output was checked against stock. The eight packaged inputs are those in NESTED.md. numreport prints speedups over v2 for float, array and both, then stock/both, followed by peak percentage changes for float, array and both relative to v2, then both relative to stock. Document rows use geometric means over files and both ensure_ascii settings.

On 65536 random floats the control run took 22.01 ms with v2, 4.80 ms with staged and 6.75 ms with both. Staged and v2 peaked at 3485689 traced bytes, both at 1257465 including a 1257025-byte result. The new formatter accounts for the speed gain. Recomputing saves memory at a time cost compared with staging the same formatter. For the integer matrix, one instruction per row reduced peak heap by 25.7% and ran 1.64x faster than v2. Non-numeric records and logs were near parity.

numrss.csv is a separate Linux high-water RSS comparison using forked children as in MEMORY.md. A million multiples of 0.125 used 20736 KiB of incremental RSS on v2, 10368 KiB with both, and 10752 KiB on stock. RSS is page-granular and varies between runs.

## Verification and limitations

The three experimental builds passed 5109 differential comparisons in total, including 1000000 random binary64 patterns and 16387 boundary inputs per build, in the debug allocator run. The combined build passed the array, scalar, nested and fuzz suites. GCC AddressSanitizer and UndefinedBehaviorSanitizer passed the combined numeric and nested checks with the C extension and C++ bridge instrumented. Leak detection was off. The interpreter, libstdc++ and LLVM object were outside instrumentation.

The tests do not prove identical output across all binary64 inputs or standard library implementations. The C++ bridge is for evaluation. A CPython integration would require a portable conversion backend and free-threaded lifetime review. No production interpreter files or tags changed.
