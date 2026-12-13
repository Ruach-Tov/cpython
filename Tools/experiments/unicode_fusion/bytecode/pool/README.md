# Sharing Weave field programs

[pooled.patch](pooled.patch) applies after [relaxed.patch](../relaxed.patch).
It adds a compiler-owned dictionary keyed by the exact literal spec, with
None standing for an omitted spec. The compiler parses each supported
spelling once during a compilation, including nested functions. The dictionary
dies with the compiler. Only emitted constants remain in the code objects.

For the two-field Cave prompt, the new disassembly omitting RESUME and
RETURN_VALUE is

```text
LOAD_FAST_BORROW  0 (t)
WEAVE_FIELD       0 (('03d', 3))
LOAD_FAST_BORROW  1 (r)
WEAVE_FIELD       0 (('03d', 3))
BUILD_WEAVE      17 (('[turn ', ('03d', 3), ' | room ', ('03d', 3), '] >>> '))
```

Both fields and both references in the plan use the same immutable tuple.
The two entries are fallback spelling and minimum sign-inclusive decimal
width. This is a parsed descriptor for a shared C renderer. There is no
per-spec native code generation. CPython's recursive constant merging can
share the descriptor across functions compiled together. Each function
still uses its own local co_consts indices. Repeated entire plans share
a constant too. Separate compile calls have independent caches.

The exact compact integer path keeps the temporary strong reference, and
only reads the width in the final build. Every other value still reaches
its own field guard in source order. A custom __format__ can distinguish
03d from 003d, mutate a later name, raise, or produce a different value
each time. Sharing stops at the program. No user result is memoized.

The low four bits of BUILD_WEAVE encode the field count minus one, so the
stack effect is available without a code object. The remaining bits index
the plan. Thus 17 selects plan 1 with two fields. Plan indices from 16
require EXTENDED_ARG. Constant compaction remaps only the index bits.
Both instructions reference constants but neither is a literal load for
the flow graph optimizer. dis displays the unpacked plan as argval.

| Prompt | Stock | Temporary reference | Pooled |
| --- | ---: | ---: | ---: |
| Bytecode bytes | 26 | 22 | 16 |
| Maximum stack slots | 5 | 3 | 2 |
| Explicit LOAD_CONST instructions | 5 | 3 | 0 |

### Parser probe

For a separate diagnostic executable, insert this line at the start of
weave_width in Python/codegen.c and rebuild. Leave it out of timed builds.

```c
fprintf(stderr, "parse %s\n", PyUnicode_AsUTF8(s));
```

Run the following with -I -B -S.

```python
import marshal
src = "def f(x): return f'{x:03d}{x:03d}{x:003d}'\ndef g(x): return f'{x:03d}'"
co = compile(src, '<probe>', 'exec')
ns = {}
exec(marshal.loads(marshal.dumps(co)), ns)
for i in range(1000):
    ns['f'](i)
    ns['g'](i)
compile(src, '<probe>', 'exec')
```

Each compilation printed one line for 03d and one for 003d. Loading and
running the code printed none. The normal tests also check identity after
marshal, full source-free .pyc reload, callback order, references, all 16
arities, and constant compaction with large operands.

### Validation

The pooled interpreter passed 19 focused tests under the debug allocator.
The same 12 CPython test modules used in the previous experiment ran 1,213
tests with 12 skipped and no failures. The three patches applied in order
to the baseline reproduced all nine modified source files byte for byte.
