# Shadow representation for Unicode results

## What could stay deferred?

In 128 pyperformance cases, 3,459,189 intermediate strings died after feeding other strings without another observed data access. They account for **71,894,609 of 289,417,042 tracked payload bytes (24.84%)**. Excluding both pprint cases leaves **20,794,611 of 229,917,044 bytes (9.04%)**. These are sums across one invocation per case. Workload sizes differ dramatically. The ratios measure opportunities in this sample and cannot predict elapsed time, memory savings or application mix.

| Case | Composition-only bytes | Tracked bytes | Share |
|---|---:|---:|---:|
| pprint_pformat | 34,100,000 | 38,300,000 | 89.0% |
| pprint_safe_repr | 16,999,998 | 21,199,998 | 80.2% |
| docutils | 11,450,403 | 97,791,197 | 11.7% |
| sphinx | 1,979,649 | 14,721,094 | 13.4% |
| html5lib | 488,566 | 844,464 | 57.9% |
| tomli_loads | 378,520 | 82,354,056 | 0.46% |

Only 84 cases published tracked payload and 48 had any candidate bytes. The probe followed 12,832,029 new allocations with zero reported drops. It recognized 6,423,880 finished results from selected producers. Payload means character count times internal storage width at publication. Initial allocation requests include spare capacity and results outside this set. The other outcomes are accessed, unused, resized and live at window close. Unused results are excluded from candidates. Missing native reads can inflate the candidate count. Some observed accesses could themselves work on segments.

### Where to prototype

Join and Unicode writer results account for 81.4% of candidate bytes. There were 1,381,289 writer-to-join and 1,204,754 join-to-writer links. Try a private builder that can pass a plan directly between these operations, keeping public str eager. Test pprint and docutils together. Compare direct copying of small pieces with retaining references. Fully 61.4% of candidate bytes are in results smaller than 64 bytes. A 1 KiB cutoff leaves 24,208,424 bytes overall and 11,508,429 outside pprint.

The model resolved 4,292,721 dependencies and could not resolve 14,046,577. The highest modeled additional live source payload was 3,686,776 bytes in docutils. Cumulative traffic and peak residency have different units of observation and should not be subtracted.

### Controls outside the suite

The suite's pprint input repeats one record 100,000 times. In sensitivity.csv, each pair of 1,000 shared versus distinct records produced identical candidate byte counts. Each distinct record has its own four-digit ID. The text is equal within a pair. One warm-up preceded each observation and output was checked against that warm-up.

| Text characters | ASCII | Last character 🐈 |
|---:|---:|---:|
| 16 | 74.33% | 71.39% |
| 128 | 59.69% | 57.36% |
| 2048 | 57.36% | 57.16% |

A separate set of 1,000 distinct dictionaries yielded 64.2% for pprint and 75.0% for HTML table construction. Joining 1,000 slices directly produced 43,890 candidate bytes. Routing identical slices through dictionary keys first reduced that to zero. A ten-character slice pinned an entire 1 MiB hashed source in the model. Copy tiny slices of large sources eagerly. Joining JSON lines before encoding added 95,150 candidate bytes beyond the 75,150 internal escaping bytes seen in both JSON examples.

## Build and validate

Diagnostic build of stock CPython 3.12.10. Strings stay eager and retain their normal object layout. Rebuild from clean sources with the patch here. This experiment is separate from json-simd-v5. Only use disposable, single-interpreter GIL builds. No installation. Use a trusted, writable output directory. The patch writes diagnostic data to paths in STR_REPORT and optionally STR_EDGES.

    probe=$PWD
    curl -fsSL https://www.python.org/ftp/python/3.12.10/Python-3.12.10.tgz -o source.tgz
    echo '15d9c623abfd2165fe816ea1fb385d6ed8cf3c664661ab357f1782e3036a6dac  source.tgz' | sha256sum -c -
    tar xzf source.tgz
    cd Python-3.12.10
    patch -p1 --fuzz=0 < "$probe/shadow.patch"
    ./configure --without-ensurepip CFLAGS='-O1 -g0'
    make -j4
    ./python -S "$probe/controls.py"
    ./python -S "$probe/validate.py"

sys._str_life(True) starts a window. False ends it. STR_BOOT enables the same window before command initialization through just before finalization. The table tracks object identities through writer reallocations and assigns fresh IDs on address reuse. Copies into fresh builders record edges from result to source. Only already published sources are eligible for model pins. Unseen sources (including literals created before the window) contribute unresolved edges. Simulated references use C metadata and never increment Python reference counts.

The first observed non-composition PyUnicode_DATA or explicit UTF-8 access releases dependencies in the model. If a result dies while another deferred result references it, the metadata remains until the last modeled reference drops. Releases cascade iteratively. The incremental peak counts previously accessed source payloads kept beyond observed death, once per source despite sharing. It omits untracked sources, possible plan metadata and allocator costs. It is a partial model, not a bound on actual memory. Resizes terminate observation separately. The probe cannot see every native access or infer that a hash, index, or UTF-8 conversion fundamentally requires flattening.

## Repeat the survey

Use Linux with Python 3.12 for the driver and development headers for SQLite, libffi, bz2 and lzma before configuring the probe. From the directory containing this README, use fresh output directories. requirements.txt records package versions including selected host packages. Other transitive host dependencies can vary.

    git clone https://github.com/python/pyperformance.git suite
    git -C suite checkout 9700d8fda7ef41b8c9fa2827f6bde6c788362906
    python3 -m pip install --target packages -r requirements.txt
    python3 -m pip install --target sdeps --no-deps sphinx==9.0.4 python-docs-theme==2025.2 docutils==0.21.2 roman==5.3.post0
    bash go.sh
    PYTHONHASHSEED=1 Python-3.12.10/python -S examples.py
    PYTHONHASHSEED=2 Python-3.12.10/python -S sensitivity.py > sensitivity.csv
    python3 summarise.py

Check the printed counts against 101 entries, 128 cases, 84 with tracked bytes and 48 with candidates. Completed entries are cached under runs. Inspect error files and rerun failed entries with bash go.sh. The published run used three concurrent processes at most, a 1400 MiB per-worker address-space limit, local Dask workers and a separate Sphinx dependency set. Package versions, scheduling and startup activity can affect counts. No repeated timing samples or confidence intervals were collected.

worker.py intercepts pyperf registrations and calls each body once (one loop for timed functions), with manifest arguments and no calibration. Command benchmarks include startup through just before teardown. Other windows exclude preceding setup. Counts combine threads in one interpreter and omit work in uninstrumented child processes. Existing binary extensions can bypass hooks.

workloads.csv and examples.csv give per-window counts. general excludes internal JSON candidates. ge64 and ge1024 are candidate bytes in results meeting those byte thresholds. extended counts modeled lifetime extensions and retained sums extra materialized payload over lifetimes. peak_pin is simultaneous extra materialized payload. access.csv aggregates by producer, storage width, outcome and first other access site. flows.csv counts resolved producer pairs. Both aggregates exclude supplementary examples.
