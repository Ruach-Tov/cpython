# Peak memory for json-simd-v2

The measured tag is 708b969 on the GIL-only Linux CPython 3.12.16 compatibility build, AMD EPYC 9V74. Follow NESTED.md through nestedbuild.py, retaining the earlier builds of new312, lean and scalar. Run the scripts added after the tag in the same scratch directory.

    python3 peak.py > fresh.csv
    python3 peakstats.py fresh.csv
    python3 peakparts.py > fresh-parts.csv
    python3 peakrss.py > fresh-rss.csv

The committed files are peaks.csv, parts.csv and rss.csv. The stock control is the host _json module. Fork is new312, the fork baseline with the compatibility adapter. Lean is the selected v1 compact mask variant. Scalar is the prior flat planner. V2 is nested. These experiments leave serializer code unchanged.

## Traced heap

peak.py verifies the eight packaged input hashes from nested-documents.csv and skips missing packages. It uses the prior synthetic cases plus six stress cases, both ensure_ascii modes. The input and reference output are built before tracing. Each encoder is warmed up. Five runs in shuffled order trace one json.dumps call each. Outputs must equal stock. The CSV records median peak bytes and the range. The result column uses sys.getsizeof and equaled retained traced bytes in all 500 rows. Peak minus result is headroom above the final size. It is not a direct peak of temporary allocations, since earlier temporaries may have been freed before output allocation.

Tracemalloc measures requested Python allocator bytes, including PyMem buffers. It excludes the C stack, allocator rounding, untracked native allocations and physical copies during realloc. For scale, GCC -O3 -fstack-usage reported a 2400-byte nested_plan frame and 112 bytes per np_visit frame on this build. Small or deeply nested cases can be sensitive to stack costs. The stock encoder also uses stack space.

peakstats.py prints group, control, case count, lower count, higher count, geometric mean change, change in sum of peaks, minimum and maximum changes in percent. Negative means lower memory for v2. Sums weight large cases more heavily and do not represent simultaneous usage.

* V2 was lower than stock on 11/16 document cases and 54/72 synthetic cases. It was lower than the adapted fork on 8/16 and 54/72. Against scalar it was lower on 12/16 and 56/72.
* Document peaks totaled 2935485 bytes for stock and 2714417 for v2, down 7.5%. Geometric mean change was -2.0%. Removing the 2496209 bytes of result strings gives 439276 versus 218208 bytes, down 50.3%. The largest document drives much of the savings.
* The separate peakparts.py build snapshots heap capacity right before allocation of the result. Number bytes used are a subset of number capacity. Inline arrays on the stack are excluded. SciPy needed 4096 instruction bytes and 8192 bytes of number capacity for 4508 bytes of staged text. The 65536-float array held 131072 instruction bytes plus 524288 bytes for 466256 bytes of text. Even perfect packing would retain most of the number buffer.

## Resident memory cross-check

peakrss.py uses an independent parent per workload and forks three fresh children per encoder after creating inputs, warming modules and trimming the glibc allocator. Tracing is off. Each child serializes once with ensure_ascii=False and reports the increase in Linux ru_maxrss (KiB) from its initial high-water mark. Output hashes are checked across siblings after measurement. This is a coarse process-level check. Page residency, allocator reuse and copy-on-write can all affect it. Workloads are scaled independently of peaks.csv.

The 16 MiB escaped prefix case fell from 33024 to 16768 KiB of extra high-water RSS. Late widening fell from 82944 to 66176 KiB. Logs were close at 16896 versus 17024 KiB. The 100000-record case rose from 7296 to 8576 KiB, the matrix from 7040 to 8576 KiB, and one million floats from 10752 to 20608 KiB. Reduced traced heap alone does not establish lower RSS or lower memory bandwidth.
