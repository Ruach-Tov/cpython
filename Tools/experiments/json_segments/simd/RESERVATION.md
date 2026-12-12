# First-string reservation experiment

Follow README.md through build.py in the scratch copy. Run these commands there on the same GIL-only AVX-512 target.

    python3 combined.py
    python3 firstbuild.py
    python3 fixedfirst.py
    python3 probe.py > probe.jsonl
    python3 memo.py
    python3 memtest.py
    python3 fuzz_escape.py ./memo.so --count 500
    python3 memfinal.py > memfinal.jsonl
    python3 memresults.py

hy2 uses hierarchical sparse masks. probe uses the SIMD sizing loop for the array reservation check. memo passes that size and pending masks to the first writer. This relies on immediate consumption under the sequence lock with no intervening callbacks. The fixed builds use 128 characters for early deferral of exact one-byte strings and 32 for direct bare strings.

memo-results.txt records one AMD EPYC 9V74 guest run. Each input starts with a string followed by 128 short values. Summary columns give first length, number of cases and geometric mean speedups over probe, hy2 and host CPython 3.12.16. Each case uses the median of 19 randomized rounds. Detail rows show default ASCII mode times in microseconds for stock, hy2, probe and memo, then stock/memo. Half uses roughly 50 percent newlines. Sparse and hex end in one newline and NUL respectively.
