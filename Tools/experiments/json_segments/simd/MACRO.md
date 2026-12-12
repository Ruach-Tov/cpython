# pyperformance json_dumps smoke test

This measures one official workload, not the entire suite. Use the scratch directory from DECIMAL.md with pyperf 2.11.0. Save python/pyperformance's pyperformance/data-files/benchmarks/bm_json_dumps/run_benchmark.py as official_dumps.py next to macro_json.py. SHA256 after stripping trailing whitespace was 663e5ee7125ae8fc28c27ab3b65e022e53700af7abdedc366dcf14268a0d4194.

    patch -s -R -o branch312.c irtrial.c emitter.patch
    inc=$(python3 -c 'import sysconfig;print(sysconfig.get_path("include"))')
    gcc -O3 -fPIC -shared -I"$inc" -I"$inc/internal" branch312.c -o branch312.so
    for n in stock cdecimal new312 nested branch312; do
        cp macro_json.py "${n}_macro.py"
        python3 "${n}_macro.py" -p 5 -n 5 -w 2 --min-time=0.05 --affinity=2 -o "macro-$n.json"
    done

For individual cases use stock and cdecimal with --cases EMPTY, SIMPLE, NESTED or HUGE individually and -p 3 -n 4 -w 1 --min-time=0.025. Choose a permitted CPU if 2 is unavailable. The wrapper selects the extension by filename in each worker and verifies outputs before timing. Measurements in macro-results.csv are separate runs on a shared AMD EPYC guest. Use the aggregate measured by the benchmark directly. The individual timings have different loop calibration.

Stock is host CPython 3.12.16, new312 is the fork baseline, branch312 is the adapted branch Modules/_json.c without the SIMD experiment, nested is v2, and cdecimal is f876971. The latter four are compatibility extensions. Branch312 was noisy. The cases contain no float values. No full interpreter or unrelated macrobenchmark claims are implied.
