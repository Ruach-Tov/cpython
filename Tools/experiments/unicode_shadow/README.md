# Shadow representation for Unicode results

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
