# Line and screen probes for Weave

Use an isolated GIL CPython 3.12 environment. The counters depend on
3.12 bytecode names. This script imports no Weave code and changes no
application source. It is a baseline for choosing integration workloads.

```sh
python3 -m pip install -r screen_requirements.txt
for i in 1 2 3; do
    PYTHONHASHSEED=$i taskset -c "$i" python3 screen_probe.py >screen_$i.csv 2>sites_$i.txt
done
```

Adjust affinity to available CPUs. The recorded runs used CPython 3.12.16
on a shared AMD EPYC 9V74 host. Each case warms up for 32 calls and measures
five independently initialized batches of 16 outputs, except 128 for tqdm
and 64 for Matrix. Timings include simulation, rendering, UTF-8 encoding
and collecting bytes. They exclude setup, screen display, writes, sleeps
and tracing. The two animations use seed 42 and an 80 by 24 canvas.
Matrix has no frame pacing or timed transition. Fire joins the returned
text rows with newlines and discards the color map.

| Renderer | Mean bytes | CPU µs (median, range) | FORMAT_VALUE | BUILD_STRING | str.format | str.join |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| [tqdm](https://pypi.org/project/tqdm/) 80-column meter | 103 | 22.65 (21–24) | 15 | 4 | 2 | 0 |
| [pyfiglet](https://pypi.org/project/pyfiglet/) standard banner | 242 | 94.35 (94–107) | 0 | 0 | 0 | 83.5 |
| [asciichartpy](https://pypi.org/project/asciichartpy/) sine wave | 1,738 | 103.34 (100–146) | 0 | 0 | 22 | 23 |
| [plotille](https://pypi.org/project/plotille/) braille plot | 4,313 | 2,299 (2,192–2,996) | 1 | 1 | 28 | 24 |
| [asciimatics](https://pypi.org/project/asciimatics/) Fire | 1,943 | 4,665 (4,456–4,921) | 0 | 0 | 0 | 25 |
| [TerminalTextEffects](https://pypi.org/project/terminaltexteffects/) Matrix | 4,189 | 532 (507–617) | 720.7 | 206.0 | 0 | 25 |

Table counts are per output. CSV counts cover a complete batch. Times are
medians and ranges across three process medians. A separate sys.monitoring
pass counts executed opcodes and Python-visible calls within the workload,
including library helpers. It does not count internal C calls. Byte hashes
include length prefixes. Hashes and counts matched across processes and
the script checks replay against the instrumented output.

[Formatting sites](screen_sites.txt) show 26,260 of 46,126 Matrix field
operations in the ANSI color helper, 19,695 in symbol formatting and 171
in brightness adjustment. These are field evaluations, not the number of
safe fusion opportunities or a CPU profile. Preserve the evaluation order
of attribute reads, indexing and calls. Measure actual guard hits before
drawing conclusions about speed. Compare Fire and FIGlet as controls for
unrelated regressions. The chart and braille plots exercise template reuse.
