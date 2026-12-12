# Recursive JSON realization plans

This is an experimental Linux x86-64 extension for the GIL build of CPython 3.12.16. Follow SCALARS.md and its prerequisites through scalarbuild.py. The AVX-512 hardware requirements in README.md apply. Build in scratch and never install these modules.

    python3 nestedbuild.py
    PYTHONMALLOC=debug python3 nestedtest.py
    python3 arraytest.py nested
    python3 fuzz_escape.py ./nested.so --count 500
    python3 nestedpaths.py
    bash nestedsanitize.sh
    python3 nestedbench.py > nested.jsonl
    python3 nestedbench.py --confirm > nestedconfirm.jsonl
    python3 nestedstats.py nestedconfirm.jsonl
    python3 nestedstats.py nestedconfirm.jsonl --csv > fresh.csv
    python3 nesteddocs.py > docs.jsonl
    python3 nesteddocstats.py docs.jsonl > fresh-docs.csv

## Scope and invariants

The existing flat fast path gets first refusal. The recursive path walks exact lists, tuples and dictionaries in their natural order. It counts punctuation, determines the final Unicode width and records one 16-bit instruction per scalar, including keys. A 32-slot identity cache reuses string sizes and offsets into a bounded mask arena. Numeric keys are quoted. Floats and large integers reuse scalarplan.h. A second walk emits directly into a single Unicode result allocation. Temporary storage includes the plan, numeric bytes and masks.

The argument retains the graph under the GIL. This relies on avoiding Python callbacks, GC-triggering allocations and GIL release through both walks. The adapter has no free-threaded locks. Do not use this design unchanged on a free-threaded interpreter. Only active ancestors count for cycle detection. Shared children are revisited. A detected cycle returns to the ordinary encoder for its check_circular semantics. The depth limit is 96 containers. The plan caps scalar entries at 1048576.

Unsupported input abandons the plan before replay. Examples include custom types, sorted keys, indentation, non-ASCII separators, nonfinite numbers with allow_nan disabled and integers wider than 2048 bits. A late fallback may duplicate earlier sizing work. Typed separators and exact built-ins are essential to the borrowing assumptions. The preserved ordinary encoder handles callbacks. This is a prototype, without fault injection or a full CPython test run.

## Tests and measurement

The debug allocator run passed 3458 comparisons and both callback-mutation scenarios. The array suite added 1886 comparisons and cycle coverage. The mixed fuzz run passed 1000 comparisons. The nested and mixed fuzz tests passed again with GCC AddressSanitizer and UndefinedBehaviorSanitizer on the C extension. regpack.o and the interpreter were not instrumented. Leak detection was disabled. The separate counter build in nestedpaths.py checks which inputs actually plan, including all packaged documents and fallback boundaries.

CSV values are median nanoseconds per json.dumps including disposal on an AMD EPYC 9V74 guest pinned to one logical CPU. The stock module is host CPython 3.12.16. The scalar module is cf47c2b. Variants are shuffled per round and checked against stock before timing. Initial and confirmation synthetic runs use 13 and 21 rounds, respectively. nestedstats prints scalar/nested and stock/nested pairs for each size, geometrically averaged over ensure_ascii settings. Counts are 1, 32 and 512 except deep, where counts are 4, 16 and 40 pairs of nested containers. The flat control normally takes the existing path.

nesteddocs loads eight JSON resources from installed packages if present. Compare SHA-256 hashes to match inputs. Parsing and I/O are excluded. No input files are redistributed. Both document CSVs use 25 rounds per case with the same shuffle seed in separate processes. Geometric means across the 32 document, mode and run combinations were 2.57x over stock and 1.80x over scalar. All 32 beat stock. The uv document with ensure_ascii disabled measured 0.98x and 1.00x versus scalar. These are warm measurements on one machine.
