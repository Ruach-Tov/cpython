# Weave integration audit

**Decision.** Start unification with the main-script recognizer and explicit
Core bindings. They ran together in one interpreter. The first change to ship
should give Core private imports and preserve public exception identities.
Do this before adding the historical JSON encoder or changing bytecode.

[Audited branch snapshot](https://github.com/Ruach-Tov/cpython/tree/e71026070bbccc1fb1f65232f1a45bdf4b5517db)
· [User guide](../../../../Doc/weave/Weave-Users-Guide.md)
· [Captured run](results.txt)

## What broke when we changed import order

We tested an in-tree Linux x86-64 GIL build of CPython 3.16.0a2+dev
with GCC 14. We rebuilt Core in a new directory. Each child process
preloaded the specified standard modules, added the experiment to its
search path and ran all 16 native bindings for the same product expression.
The trials used no switch, quiet mode and explain mode. Each column below
gave the same count in all three modes.

| Modules loaded before Core | Original, out of 16 | Private trial, out of 16 |
|---|---:|---:|
| Neither | 16 | 16 |
| json | 9 | 16 |
| xml.etree.ElementTree | 12 | 16 |
| Both | 5 | 16 |

That is **126/192** successful native calls in the original layout and
**192/192** in the private trial. The calls repeat a two-row fixture across
configurations. They measure compatibility, not throughput or independent
application coverage. No Python replay counts as a native success.

* [build.sh](../build.sh) exposes the scanner in _unified.so through
  an _json.so symlink and builds _elementtree.so alongside it. Importing
  the standard modules first leaves their original accelerators cached.
  Adding a directory later cannot change existing references.
* The ordinary JSON scanner does not take the private demand arguments.
  All four JSON inputs failed. CSV sum still worked through _unified.csv.
  CSV text and array destinations relied on _json._csv_output or
  _json._csv_matrix, so three CSV bindings also failed.
* Ordinary XMLParser lacks the selective text and event methods. All four
  XML bindings failed. With both libraries preloaded, only the dictionary
  bindings and CSV sum worked.
* These are exceptions during binding or execution. The public binding
  replays a declined result, but cannot repair an incompatible extension.
  A dedicated process started with the documented module path already in
  place is the working control.

## The smallest useful counterexperiment

[audit.py](audit.py) stages two extensions under _weave_trial in a temporary
directory, selects the private scanner and parser explicitly, and directs
CSV calls to the private implementation. It leaves the public modules
loaded and checks their identities. It does not patch the interpreter,
edit generated inputs in place or install anything.

This first fixed all valid rows. Two existing suites still failed after
3,328 successful native comparisons in the matrix run. Each extension
instance constructs its own ParseError class. Both errors printed the same
qualified name, but an ordinary ElementTree handler missed the private one.
[xml_bridge.py](xml_bridge.py) translates this error at the boundary. The
probe checks exact class, arguments, Expat code and position after a valid
row followed by a malformed ending. Exception chaining and traceback identity
remain observable. A production parser should reuse the public exception
class directly.

Each [probe](probe.py) also computes an exact third, exercises ordinary JSON
and XML, and calls an ordered-pair function on integers and floats.
Explain mode must report reduction and fallback. Quiet mode checks lazy
module loading and identical answers, which alone do not prove a fast hit.

## Integration inventory

“Tested” describes the specific runs below. “Reviewed” means source and
build review only. The historical experiments have different prerequisites.

| Family | Evidence and dependencies | Integration action |
|---|---|---|
| [Script recognition](../support/README.md) | Tested. Python/pythonrun.c selects a main file, installs guards and loads Lib/_weave. Permutations, power sums, triangles, windows and rolling moments share this entry. | Keep the cheap disabled path. The support compiler, cost and recognition modules already forward to the library. Keep imports lazy. |
| [Core](../README.md) and [validation](../VALIDATION.md) | Tested. Dictionary, JSON, CSV and XML readers share a capsule and sum, JSON, CSV and array destinations. Arithmetic overflow can continue with Python integers. | Move Python helpers under one package. Keep the distinction between a missing backend, a per-row decline and an input error. |
| [Demand and output](../../json_segments/decode/multiformat/README.md) | Tested through Core's subset. [prepare.sh](../prepare.sh) stages integer scanning, repeated keys, projection, reductions, conditional decisions, continuations, writers and XML event patches. | Maintain a single source for the scanner, demand states and sinks. Test filters, duplicate fields, error order and array conversion separately before expanding public coverage. |
| [Array fusion](../../json_segments/decode/multiformat/fusion/README.md) | Reviewed. The later affine option is separate from the base arrays staged by Core. | Advertise direct rounding and fused arithmetic only on a capable backend. Check tie cases against the selected policy. |
| [Precision](../NUMERIC.md) and [progressive arithmetic](../HANDOFF.md) | Tested base policies. Rebuilt progressive, algebra and graph variants for the optional checks. The native decimal build depends on compiler support for 128-bit integers. | Keep ordinary Python, lexical transport, exact arithmetic and diagnostics explicit. Share validation and continuation conventions. Preserve the Python implementation. |
| [Search](../EGRAPH.md), [tiers](../TIERS.md) and [sessions](../PERSISTENCE.md) | Tier and persistence checks passed separately. The adaptive extension builds from graph_native. The tier selector imports both native guard and adaptive code. SQLite is optional for sessions. | Keep search and storage off the startup path. Include policy, backend and proof version in cache identity. Revalidate every restored plan. |
| [Recurrences](../RECURRENCE.md), [scans](../MATRIX_SCAN.md) and [powers](../FINAL_POWER.md) | Tested recurrence and final-state suites. The offline final compiler imports matrix_scan, inspect_loops and recurrence, pulling in progressive numeric code and fixture modules. | Split reusable affine analysis from benchmark imports. Require explicit proof that intermediate states and per-step rounding can be omitted. |
| [JSON writing](../../json_segments/simd/README.md) and [record reuse](../../unicode_fusion/bytecode/pool/radix/pipeline/json/fieldtest/scalar/records/README.md) | Reviewed. The early SIMD build assumes specific AVX-512 features and 3.12 internals. Later 3.16 encoder trials use separate adapters. Core's JSON output is a record writer. | Port a scalar sink first, preserve encoder customizations and circular checks, then dispatch SIMD by CPU capability. Keep the [blocking stream](../../json_segments/simd/STREAMVEC.md) API explicit. |
| [Unicode assembly](../../unicode_fusion/README.md), nested transforms and properties | Reviewed. The early template module and Core both import as weave. Several multiformat experiments also use that name. Common assembly links separate JSON objects. | Give templates and record plans separate qualified names. Share ownership rules, character facts and sinks without changing the public string layout. |
| [Field bytecode](../../unicode_fusion/bytecode/BUILD.md) and [Pipeline](../../unicode_fusion/bytecode/pool/radix/pipeline/README.md) | Reviewed. F-strings, pooled specs, indexing, radix parsing and native arithmetic form a patch sequence with private bytecode versions. Join and renderer experiments also use compiler or import hooks. | Keep caches separate. Port one guarded transformation at a time. Recheck evaluation order, tracing, temporary ownership, tier transitions and cache invalidation. |
| [Lifetime instrumentation](../../json_segments/lifetime/README.md) and [shadow studies](../../unicode_shadow/README.md) | Reviewed. These observe candidate strings and allocations. | Keep diagnostics in dedicated builds. They do not provide a deferred str ABI. |

## Release gates

1. **Names and ownership.** Replace the scratch rewrites with maintained
   imports and module definitions. Remove generic top-level helper imports.
   Keep the public XML error class. Check both import orders in a regular
   installed build as well as the source tree. The private trial still uses
   top-level _unified and weave and depends on symlinks.
2. **One build per supported configuration.** Replace historical patch staging
   with maintained sources. Version capsule layouts together with their
   consumers. Two-byte instruction words in different experiments describe
   different operations. Do not exchange them based on width alone.
   The current Core module uses a static target type and declares module
   size −1. Test isolation before promising subinterpreter support.
3. **One explanation interface.** Report recognition, eligibility, selection,
   execution, continuation and fallback separately. A disassembly alone
   cannot establish that a native call ran. Keep exact policies opt-in.
4. **Before enabling by default.** Compare cold start, warm latency and memory
   against a matched control. Exercise import cycles, malformed input,
   callbacks, cancellation, tracing, debug and sanitizer builds, non-AVX
   machines, free-threaded builds and multiple interpreters. Those checks
   remain open. No performance claim follows from this audit.

## Reproduce

Use a disposable Linux checkout with the in-tree GIL interpreter built,
GCC with 128-bit integer support, Bash, patch, Python 3 and SQLite.
Run from the root with assertions enabled and a clean environment.

```bash
set -eu
export W="$PWD/python"
cd Tools/experiments/weave_core
out=$(mktemp -d)
trap 'rm -rf "$out"' EXIT
DEST="$out" bash build.sh
"$W" -B integration/audit.py "$out" --verify --extended
PYTHONPATH="$out" "$W" -m unittest test.test_json test.test_csv \
    test.test_xml_etree test.test_xml_etree_c
(cd support && "$W" -m unittest check_explain check_moments \
    check_triangles check_windows check_rolling)
```

The default audit runs 24 fresh processes. Original late-import failures
are diagnostic controls. Failures in the original clean control or any
private configuration fail the run. The six additional Core scripts use
the private layout with --verify. The optional [extended build](extended.sh)
uses its own temporary source copy and runs four suites in separate processes.
They do not establish that every backend can run simultaneously.

The standard-library command uses the original staged extensions and ran
959 tests with 18 skips and no failures. The five support suites ran 41
tests with no failures on the base fork. The captured run records the
private and optional checks. No generated binaries belong in the repository.
