# Realizing a flat array in one output allocation

Experimental GIL-only CPython 3.12.16 extensions. Follow RESERVATION.md through memo.py in the scratch copy. Use the same hardware and compiler prerequisites as README.md. Run without Python -O so test assertions stay active.

    python3 arraybuild.py
    python3 arraytest.py
    python3 fuzz_escape.py ./fusedarray.so ./checkedarray.so --count 500
    python3 arraybench.py > array.jsonl
    python3 arraybench.py --confirm > arrayconfirm.jsonl
    python3 arraystats.py arrayconfirm.jsonl
    python3 arraycsv.py array.jsonl arrayconfirm.jsonl > array-results.csv

## Scope

The prototype replaces the reservation and normal writer for eligible top-level exact lists and tuples with at least two exact one-byte strings, an ASCII item separator, no indentation, a built-in encoder and no active markers. Wider Unicode, mixed and nested input use the memo checkpoint. The fast path borrows items from the live sequence across two passes under the GIL. The adapter has no real free-threaded locks. Do not install these modules.

The first pass computes the quoted length of each string, adds separators and brackets, and selects the output character width. It records a two-byte instruction per element and up to 128 KiB of optional mask data. Up to 128 instructions live on the stack. Adjacent identical objects reuse length and instruction. The second pass fills a single Unicode allocation. It copies clean strings and emits escapes into their final positions. Partial planning can fall back before output allocation.

fusedarray checks eligibility during sizing. checkedarray checks all element types first to avoid sizing a large prefix twice on late fallback. Prefer checkedarray on unknown input. Both rely on the absence of user callbacks during planning and replay.

## Results

array-results.csv contains per-case median nanoseconds per json.dumps including disposal, pinned to one logical CPU on an AMD EPYC 9V74 guest. Each case was checked against host CPython outside the timer. The initial 13 rounds and confirmation 21 rounds used separate shuffle seeds. arraystats.py reports length and geometric means over both ensure_ascii modes of memo/fused, memo/checked and stock/checked. These synthetic hot data are not application throughput estimates.

In the confirmation run, distinct 32-character strings with trailing newlines reached 3.08x over memo and 3.46x over stock on checkedarray. At 65536 characters the corresponding ratios were 1.05x and 26.39x. A penultimate integer at that length gave 0.64x over memo for fusedarray and 1.02x for checkedarray. With 8-character strings and a penultimate integer checkedarray still reached only 0.51x versus stock. Repeated references benefit from shared plans and hot input. The half pattern shares its pseudorandom suffix between distinct strings. See arraybench.py for exact inputs.

The two builds passed 3772 differential comparisons, two cycle checks and 2000 mixed-document fuzz comparisons in total. Memory failure injection and free-threaded safety remain untested.
