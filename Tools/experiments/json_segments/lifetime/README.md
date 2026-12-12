# Which Unicode results could skip materialization?

This diagnostic patch targets a separate, stock CPython 3.12.10 source tree. It leaves this fork's interpreter unchanged. It observes eager string lifetimes to estimate opportunities for a deferred builder. It does not implement lazy strings.

## Reproduce on Linux

From this directory, in a fresh scratch copy with GCC, make and patch installed, run the following. Only use a single thread and one interpreter. The probe has process-global state and requires rebuilt headers. Never install this build.

    probe=$PWD
    curl -fLSs https://www.python.org/ftp/python/3.12.10/Python-3.12.10.tgz -o source.tgz
    echo '15d9c623abfd2165fe816ea1fb385d6ed8cf3c664661ab357f1782e3036a6dac  source.tgz' | sha256sum -c -
    tar xzf source.tgz
    cd Python-3.12.10
    patch -p1 < "$probe/lifetime.patch"
    ./configure --without-ensurepip CFLAGS='-O1 -g0'
    make -j6 python
    gcc -O2 -DNDEBUG -shared -fPIC -I. -IInclude -IInclude/internal -DPy_BUILD_CORE_MODULE Modules/_json.c -o _json.so
    export PYTHONPATH=.
    ./python -S "$probe/controls.py"
    PYTHONHASHSEED=1 ./python -S "$probe/measure.py" > detailed.csv 2> totals.csv
    diff -u "$probe/details.csv" detailed.csv
    diff -u "$probe/summary.csv" totals.csv

## Interpretation

Each workload warms up once, collects garbage, calls sys._str_life(True), runs once and calls sys._str_life(False). The side table uses non-owning object addresses and records fresh nonempty PyUnicode_New allocations. Empty singletons and identity returns do not produce new entries. Pending writer buffers follow compact reallocations. At known publication sites we record the final payload as code points times storage width, excluding headers and terminators. A resize after publication ends observation separately from deallocation. Still-live objects are also separate. The tool rejects lost entries and requires the outcome counts to reconcile with births.

A candidate was published, used in at least one recognized composition, and freed in the window with no other observed character access after publication. The hooks distinguish join, repeat, substring and selected copying into concat, append, join and Unicode writers. The PyUnicode_DATA hook covers rebuilt callers. UTF-8 conversion has extra hooks for direct ASCII paths. Length alone is harmless. Hashing, indexing and encoding count as other access. A hash or index might itself be implemented over segments later. Direct field accesses, preexisting pointers and uninstrumented native code can bypass observation. Copying during a failed operation may also register. Treat these as candidates, without inferring necessity, speedup or net memory saved.

[Summary](summary.csv) has initial allocation counts and requested payload bytes, then tracked results, candidate counts, publication payload and candidate payload bytes, resizes and survivors. Initial sizes can differ substantially from final sizes. [Details](details.csv) separates the six general producer classes, internal JSON temporaries and unclassified allocations. For unclassified entries the access flags are unknown and size is the initial request. Size bins are below 64, 64–1023 and at least 1024 bytes. Coverage varies greatly. Only 38 of 1,608 allocations during compilation reached known publication sites. Do not extrapolate one percentage to CPython.

## Findings

* The four pyperformance-style dumps cases create 81,000 candidate fragments in stock _json, totaling 483,000 bytes. All are internal to serialization and overlap the motivation for the existing experimental encoder.
* In the paired JSON pipelines, encoding each record directly yielded zero candidate completed documents. Joining the same documents first yielded 1,000 of 1,000, totaling 91,260 bytes. The final joined string was encoded. These results isolate the opportunity beyond internal JSON optimization.
* textwrap.fill classified 6,992 of 7,658 results as candidates, 78,654 of 175,882 bytes. Many are tiny. The HTML example includes a large join and a nearly complete table prefix, so avoiding just two intermediate buffers could account for 93,787 bytes.
* All 1,000 source slices qualified before direct joining. None qualified when first used as dictionary keys. The += loop used a resize and is excluded.

Eleven lifecycle controls passed. The detailed CSV was identical across three fresh processes using hash seeds 1, 2 and 3. Counts apply to the supplied inputs only.
