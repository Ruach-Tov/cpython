# Weave input experiment 6 — one row program for JSON, CSV and XML

[Four ordinary Python functions](examples.py) produce the same eight bytes
for a sum of products. Only the input bindings differ. This opt-in build
uses the [previous experiment](../infer/README.md) as its starting point.

## Try it

Build the previous experiment and prerequisites first, retaining W as
the absolute path to the GIL CPython 3.16 Pipeline executable. Use GCC
or Clang with checked arithmetic builtins. From this directory run

```sh
export WEAVE_MODE=indexed PYTHONHASHSEED=1
sh build.sh
sh check.sh
sh sanitize.sh
sh run.sh
sh programs.sh
PYTHONPATH="$PWD/shared" "$W" - <<'PY'
import weave
plan = weave.compile_sum('a * (b - a)')
for source, text in [
    ('json', '[{"price":2,"quantity":5}]'),
    ('csv', 'quantity,price\n5,2'),
    ('xml_attributes', '<root><row quantity="5" price="2"/></root>'),
    ('xml_children', '<root><row><price>2</price><quantity>5</quantity></row></root>'),
]:
    print(source, weave.bind(plan, source, 'price', 'quantity')(text))
PY
```

## Contract

[weave.h](weave.h) contains no Python types, serialization logic or field
names. A producer supplies two signed 64-bit operands per record. Every
instruction is a pair of bytes in opcode, operand order. LOAD (1) selects
slot 0 or 1. ADD (2), SUB (3) and MUL (4) combine the top two values in
left-to-right order. SUM (5) commits one result to a zero-initialized
accumulator. Non-load operands must be zero. Before execution the verifier
checks both inputs are used, stack discipline, terminal SUM, operand bounds
and the 32-instruction limit. A common product pattern takes a direct
checked path. Other expressions use a stack interpreter. Both commit only
after every intermediate operation and the final addition fit.

[weave.py](weave.py) compiles a restricted expression AST and binds names
and source separately. For example, the expression a*b gives
`01 00 01 01 04 00 05 00`. Failed integer guards or overflow restart
with standard Python evaluation from the beginning. Large inputs can pay
for two scans. The caller must supply a complete replayable document.

- JSON reuses the hybrid scanner and its field decisions. Last duplicate
  wins. The earlier private two-key product interface still works.
- CSV accepts exact str with the standard Excel dialect and newline=''.
  It binds names once per header, follows column order, skips blank records,
  and supports quoted commas, escaped quotes and embedded line breaks.
  A raw byte count above the field limit, unsupported quoting, invalid or
  missing operands, non-ASCII digits and long numbers take the standard
  DictReader path. UTF-8 is obtained through CPython's cached view. For a
  fresh wide string this can allocate a full encoding. This is not yet a
  streaming file reader.
- XML uses ElementTree's XMLParser with a native event target, retaining
  the standard XML parser. Record selection is by exact direct child tag,
  with either attributes or the first matching direct child text. The
  explicit API accepts expanded namespace names. Split text events share
  a bounded buffer. Mixed selected content and conversion misses finish
  XML validation before falling back. The target avoids a full Element tree
  but still receives names, attribute dictionaries and text from the parser.
  No general XPath or custom entity resolver is implemented.

[frontend.py](frontend.py) recognizes single-return generator sums in
trusted modules loaded explicitly with frontend.load. It matches two
literal field names and a small set of producer shapes shown in examples.py.
It retains the original body for guard misses. Use standard library
bindings, default dialect and ordinary builtins. There are checks for
rebinding, tracing and profiling, but no general protection against
in-place library mutations or concurrent changes. This standalone frontend
does not install an interpreter-wide hook or persist a bytecode cache.

## Measurements

| Unchanged function | 2,048 rows × 2 | 256 rows × 40 |
| --- | ---: | ---: |
| CSV DictReader | 75.01× | 36.86× |
| JSON loads | 5.45× | 5.14× |
| XML attributes | 1.31× | 1.09× |
| XML child elements | 1.18× | 0.98× |

[Application timings](program-times.csv) and [summary](program-summary.csv)
compare ordinary source with the guarded compiler using that same source.
All input construction, compilation and plan binding are excluded.
The CSV comparison includes creating a StringIO and DictReader each call
on the baseline. The narrow CSV CPU range was unusually wide (70.70–146.98×).
The independent prebound run measured 77.19× (74.37–80.35×). Against
indexed csv.reader skipping the header and using known positions the
prebound result was 21.23× narrow and 19.07× wide.

[Explicit plan timings](times.csv) and [summary](summary.csv) include
a compound expression (35.06× CSV, 5.39× JSON), multiline quoted fields
(70.64×), warm Unicode (74.71×) and fresh Unicode including bytes.decode
on both sides (42.76×). Late CSV overflow spans parity (0.90–1.24×).
The [pilot](pilot.csv) used ASCII-only CSV and a slower general fallback.
For XML the parse-only control compares tree construction with a target
without start, end or data handlers. For wide children this ratio is
1.73×. With full event handling the improvement disappears. This suggests
measuring callback and conversion costs before extending XML coverage.

The narrow compiled CSV run reported zero warmed Python MEM/OBJ requests
versus 8,396 for ordinary source. This counter excludes setup, input
storage, native stack and any uninstrumented allocation. Wide child XML
went from 1,882,913 cumulative requested bytes to 1,208,649. These are
neither peak memory nor direct energy measurements.

Each experiment uses matched extensions on one interpreter. Two persistent
workers alternate first position across 12 paired rounds per CPU (1–5).
The harness checks result digests and measures process CPU time. Each
ratio is a median of per-CPU median paired baseline/candidate ratios, with
CPU extrema rather than confidence intervals. Workloads are synthetic.

Verification includes 7,056 cross-format comparisons and frontend checks,
648 prior compiler comparisons, 4,231 reduction checks, 4,451 projection
comparisons and 1,812 key cases. The new script and the three prior decoder
scripts also passed under extension ASan and UBSan with leak detection off.
The JSON, CSV and ElementTree suites ran 959 tests with 18 skips.
