# Flat scalar JSON plans

Follow ARRAYPLAN.md through arraybuild.py in the same scratch directory. This is a CPython 3.12.16 GIL-only AVX-512 extension experiment. It uses internal PyLong fields and has no CPU dispatch. Never install it.

    python3 scalarbuild.py
    PYTHONMALLOC=debug python3 scalartest.py
    python3 arraytest.py scalar
    python3 fuzz_escape.py ./scalar.so --count 500
    python3 scalarbench.py > scalar2.jsonl
    python3 scalarbench.py --confirm > scalarconfirm.jsonl
    python3 scalarbench.py --confirm --repeat > scalarrepeat.jsonl
    python3 scalarstats.py scalarrepeat.jsonl
    python3 scalarcsv.py scalar2.jsonl scalarconfirm.jsonl scalarrepeat.jsonl > fresh.csv

## Representation and limits

The existing exact flat array path preflights strings until the first other item. From there scalar_array checks all remaining types before sizing. String-only arrays keep their specialized loop. Nested input, subclasses, wide strings, indentation and custom encoders retain the prior implementation. No recursive planning is introduced.

Scalar instructions occupy unused codes above the string mask offsets in the two-byte plan. True, false and null have fixed encodings. Compact integers use direct decimal stores. Larger magnitudes through 64 bits use pairs of decimal digits and the sign is handled separately. Integers of 65 through 2048 bits use CPython decimal conversion. Beyond 2048 bits the normal encoder retains responsibility for large integer conversion and digit limits. The bound keeps planned integers below the minimum configurable 640-digit limit.

Finite floats use CPython's round-trip conversion with the integral .0 flag. Nonfinite values get the JSON encoder's permissive spellings or take the original error path when allow_nan is false. Formatted numbers occupy temporary byte storage until emission. Adjacent identical staged objects reuse the previous output slice. This storage can grow with the serialized numeric payload and was not profiled for peak memory. Only the final Unicode result uses one exact allocation.

## Measurements

scalar-results.csv records median nanoseconds per json.dumps including disposal on a pinned AMD EPYC 9V74 guest. The stock control is the host CPython encoder. Checked is the previous checkedarray prototype. Each variant was checked against stock output before timing. scalar.jsonl refers to the first revision f501525 (17 rounds) which staged noncompact integers. scalar2.jsonl uses direct 64-bit emission (17 rounds). The two confirmation runs use 25 randomized rounds apiece with different seeds. scalarstats prints checked/scalar then stock/scalar for each of 8, 128 and 4096 elements, using geometric means across the two ensure_ascii settings.

The integer workload uses uniform signed values below 100 million in magnitude. IDs are positive values in [2**60, 2**63). Mixed groups contain an integer, string, float, boolean, null, escaped string, Latin-1 string and boolean. The late case ends in an integer after escaped strings. Nested dictionaries are a fallback control. These synthetic warm measurements are sensitive to host contention. In particular the first confirmation run has unusually slow controls on the signed integer case with ensure_ascii disabled.

The final build passed 2284 scalar comparisons including output and exception checks, 1886 existing array comparisons, a cycle check and 1000 mixed-document fuzz comparisons. Free-threaded builds and allocation failures remain untested.
