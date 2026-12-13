# Choosing a realization strategy inside a producer

Stock CPython 3.12.16 on Linux x86-64, GCC 14.2 -O3, GIL enabled. These are opt-in adapters on the same interpreter. No modification to str, the interpreter, html.escape, or installed packages. The benchmarks substitute the private pprint method within their own process. The extension is built against the full 3.12 API. Existing clients need no rebuild.

## Small inputs first

Speedups are relative to stock Python code in the same run. The previous prototype is timed again as old. The slice cases join 1,000 strings after removing their first and last characters, with the stated prefix length plus a decimal suffix. The HTML case escapes and wraps 1,000 rows. Traced peaks are in bytes.

| Workload | Previous | Native | Native process range | Stock → native peak |
|---|---:|---:|---:|---:|
| Singleton dict repr | 0.74× | 3.58× | 2.17–4.09 | 990 → 335 |
| HTML table | 0.85× | 3.34× | 3.33–6.07 | 202300 → 122948 |
| 80-character slices | 0.33× | 8.92× | 7.43–10.55 | 215885 → 91043 |
| 1024-character slices | 0.44× | 5.54× | 5.29–5.79 | 2103885 → 1035043 |

The single-entry fast path takes exact scalar keys and values with ordinary printer settings and an empty context. It avoids sorting and recursive dispatch. Other cases use the prior guarded method, including streaming for nested containers. As in the previous prototype this changes stack visibility. In particular it skips the usual id call and its audit event on eligible singletons. Integration would require audit and callback review.

The C producer snapshots exact lists as tuples and borrows references only during the call. A regular slice range can be regenerated from the snapshot without a tuple per field or a persistent plan. The earlier eager-copy policy still applies to saved slices in slices.py. HTML plans retain formatted integer digits and escape decisions. Small HTML plans fit on the stack. The template is fixed and uses exact tuple rows with machine-long IDs. Unsupported shapes and custom objects go through the Python reference implementation. The gains include moving loops and formatting into C, avoiding intermediates and specializing the producer.

## Destination selection

The first implementation (36f1092, initial.csv) regressed on long unescaped HTML and widening. The final one screens long ASCII fields for five escape characters, uses memcpy for matching widths, and uses PyUnicode_CopyCharacters for width conversion. The unescaped 2048-character HTML case reached 23.80×. This includes bypassing repeated Python html.escape scans.

For UTF-8 the default loop writes directly, copying ordinary ASCII runs. For slices it samples up to 16 rows. If a majority have at least 64 selected characters and supplementary characters at two positions, it tests whether every selected character needs four UTF-8 bytes. Only full verification permits fixed-stride emission. Otherwise this dense branch assembles Unicode and calls CPython's encoder. Sampling affects performance only. Lone surrogates preserve strict encoding failures, including the full offending string and offsets.

| Sliced input to UTF-8 | General direct | Native str then encode | Adaptive | Stock → adaptive peak |
|---|---:|---:|---:|---:|
| 999 ASCII fields of 1024 characters and one emoji | 35.63× | 1.28× | 39.84× | 8183965 → 1031125 |
| 1000 fields of 128 emoji | 0.65× | 1.72× | 5.62× | 1093124 → 520145 |
| 1000 fields of 127 emoji and one ASCII character | 0.72× | 1.73× | 1.59× | 1093124 → 1032205 |

The late emoji uses the same underlying direct loop in two modes. Their timing difference reflects measurement variation and dispatch. The automatic choice incurs a failed fixed-width check on the mixed case. The strategy is heuristic. Callers can request adaptive=False to favor direct output and lower peak space on mixed data. The reference for bytes is the full Python slice or HTML operation followed by encode, excluding I/O.

## Verification and reproduction

    bash build.sh
    PYTHONMALLOC=debug python3 test_assembly.py
    python3 check_spans.py
    python3 verify.py /path/to/Python-3.12.10/Lib
    PYTHONHASHSEED=1 python3 strategies.py > final.csv
    PYTHONHASHSEED=2 python3 strategies.py > final2.csv
    PYTHONHASHSEED=3 python3 strategies.py > final3.csv
    python3 compare.py final.csv final2.csv final3.csv > summary.csv

The assembly tests cover 5,000 generated inputs plus long runs, supplementary code points, escape boundaries, narrow slices, surrogate errors, unusual integers and fallbacks. Each printer mode passes 515 differential cases and 44 upstream tests including one expected failure. The direct and Limited API readers check compatibility on this interpreter.

Each process pins to one allowed CPU and calibrates batches to about six milliseconds per method. Eleven randomized rounds per case measure process CPU and wall time without tracing. Ratios are the median of paired stock/variant times per process, then the median of three process medians. Ranges summarize those three medians. Individual pairs can cross 1 even where all process medians exceed it. No confidence intervals are implied. One separate tracemalloc peak per process excludes prebuilt inputs and is summarized by its median. This shared host was noisy. All 25 selected case medians beat stock. This is a focused microbenchmark, with no claim about a whole interpreter or arbitrary producers.
