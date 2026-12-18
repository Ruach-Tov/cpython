# How small can the common Weave representation be?

December 18, 2026 · [Rendering baseline](https://github.com/Ruach-Tov/cpython/commit/9759062a8852e8cea257ada9b248e357321ff99d) · [Executable audit](integration/audit_ir.py)

**Keep three computation forms for the next prototype.** A strict operation,
a lazy choice and an ordered fold were sufficient for the tested examples.
Two forms also worked, at a measurable cost in expression size and evaluation
steps. The experiment gives an upper bound for these examples. It does not
establish a universal minimum or replace the interpreter's specialized plans.

## The smallest useful distinction

A literal or a reference supplies an operand. The experiment uses three ways
to compute a value from operands.

| Form | Evaluation rule | What an optimizer must preserve |
|---|---|---|
| Apply(op, args) | Evaluate operands left to right, then invoke a named primitive | Conversion, value, exception order and number of observable evaluations |
| Choose(test, yes, no) | Evaluate the test once and exactly one arm | Unselected reads, conversions and exceptions remain absent |
| Fold(domain, seed, item, state, step) | Evaluate the domain and seed, then update state in iteration order | Multiplicity, order, empty result, state lifetime and any per-step rounding |

References use lexical bindings. Fold binds its item and state in the step only.
If references and literals count as separate syntax there are five forms.
The three-form count excludes both, and it excludes the primitive vocabulary.
The reference evaluator names operations for arithmetic, comparisons, indexing,
pairs, ranges, permutations, conversions, escaping, encoding and source access.
It has no opaque report, moving-average or assignment-sum operation. Domain
construction such as permutations still carries real semantics.

## Experiment

From the repository root after the [unified build](UNIFIED.md), run

```sh
./python -I Tools/experiments/weave_core/integration/audit_ir.py
```

The audit reads the real [report definitions](integration/bench_sources.py),
calls the script recognizer, and lowers a restricted subset of its plans.
It separates the source adapter from the expression. Each adapter supplies
typed logical fields. The three filtered pages then have **structurally equal
expression trees**, including the same separator logic, multiplication,
HTML escaping and final UTF-8 encoding. The two quote-disabled fragments
also have equal bodies. Five definitions therefore produce two distinct
bodies on these fixtures. A new source binding still has to pass its own guards.

The reference evaluator uses ordinary Python readers and constructs strings.
It checks semantics on the examples. It is deliberately separate from the
native writers, which avoid intermediate documents. Each report is compared
with its unmodified function and with a required native result.

| Lowering | Three forms, nodes | Two forms, nodes | Three forms, steps | Two forms, steps |
|---|---:|---:|---:|---:|
| Each filtered page | 23 | 33 | 388 | 740 |
| Each unfiltered fragment | 11 | 11 | 291 | 291 |

Each test document has 32 rows. The filter accepts 16. Node counts include
each occurrence of Apply, Choose or Fold in a tree, before sharing. Steps
count executed computation nodes plus one per fold iteration. Reads of a
literal or reference are free in this model. Reader internals, primitive
costs and allocation are excluded. These numbers are independent of the
[wall-clock rendering measurements](integration/sources.csv).

### Can we remove choice?

For each choice, bind the Boolean test once by folding over a singleton.
Use two folds with complementary trip counts of zero and one. The active
arm writes a singleton containing its result into an initially empty tuple.
Unbox it after both folds. Fresh bindings avoid variable capture. Even None
and an empty tuple are valid results. The audit records which arm runs and
checks that the unselected arm can contain a failing lookup.

This removes one form while adding ten nodes per filtered page and about
91% more evaluation steps in this reference machine. A strict function
receiving both already evaluated arms would be incorrect. Keeping Choose
also exposes the condition under which a read is required. Lowering it to
the existing decision graph is more direct than recovering that condition
from the two complementary loops.

## What the current implementations already know

| Family and implementation | Possible common description | Facts that must survive lowering |
|---|---|---|
| [Record compiler](backend/unified.py), [machine](backend/machine.h) | Fold rows, choose consumers, apply field operations | Validation order, duplicate resolution, possible and required fields, checked overflow and exact continuation |
| [Writers](backend/output.h), [Unicode builder](../unicode_fusion/builder.h) | Fold ordered fragments with a typed accumulator | Source ownership, quote policy, transform nesting, separators, encoding and private completion |
| [Integer prover](prover.py) | Rewrite arithmetic under a domain proof | Validation can remain after a value vanishes |
| [Numeric plan](numeric_plan.py) | Lower postfix words to strict expressions | Python binary64 versus exact semantics, spelling, signed zero, exception order and destination rounding |
| [Recurrences](recurrence.py) | Fold changing state | Per-update rounding and reporting order constrain reassociation |
| [Pair and triangle plans](../../../Lib/_weave/moments.py) | Nested folds over ordered or triangular domains | Symmetry proof, diagonal terms, prefix order and exact integer guards |
| [Window plans](../../../Lib/_weave/rolling.py) | Fold over starts and fold over each slice | Bounds, stride, complete windows, overlap and division policy |
| [Permutation compiler](../../../Lib/_weave/compiler.py) | Fold an injective domain with a final division | Uniform weights, distinct indices, exact numerator, rounding and profitability |

The numeric test translates the actual postfix programs for four operators
and two policies. All 24 finite examples match including result type.
It does not model decimal context, nonfinite inputs, negative zero or all
destination policies. The mathematical tests are hand-written descriptions,
not automatic translators. Seven pair sums, 28 windows and seven permutation
totals agree with independent formulas. Enumerating permutations is a
small-input oracle. The optimized runtime should keep its contraction.
The recurrence and general Unicode builder rows above are design mappings only.

## What an expression alone cannot promise

1. **A field has a time at which it becomes final.** JSON takes the last key,
   XML findtext the first matching child. CSV binds the last duplicate header.
   A false JSON test can become true on a duplicate. A reader may drop data
   early only if it can recover the data or prove the decision final.
2. **A zero can owe a read.** In the audited plan q*p − p*q the prover removes
   both products. The native binding still declines a missing p. Under an
   enclosing false predicate, reading p can itself be an error. Attach each
   obligation to its execution condition. An unconditional union of fields
   can raise errors on skipped rows.
3. **Arithmetic policy affects meaning.** The numeric programs for 1/3 have
   identical opcode sequences. The bound conversions determine whether the
   result is a rational or a rounded float. A mathematical identity cannot
   justify changing that choice.
4. **Ownership depends on the producer.** JSON offsets refer to a live
   immutable document. Expat callback buffers expire on return. The XML
   target copies selected text. Sharing a logical expression does not allow
   sharing a borrowed pointer across these lifetimes.
5. **Fallback depends on visibility.** A trailing syntax error can invalidate
   a fully rendered prefix. Private output can be discarded and Python can
   replay the input. A socket write requires a different protocol. No
   irreversible effects are admitted by this prototype.

The existing [field demand flags](field_demand.py) already combine validation,
value and spelling requirements by set union. A useful next experiment is
to key those flags by logical field, condition and source version. Join demands
only for compatible observations. Keep evaluation order, lifetime, numeric
policy and the publication boundary explicit on the plan. Two consumers can
share a read without acquiring permission to share a conversion or a write.

## Recommendation

Make the next compiler change in shadow mode. Lower the existing record
recognizer to the three forms alongside its current path. Compare outputs,
exception type and arguments, ordered reads, native declines and publication
points. Require agreement on skipped fields, late duplicate keys, malformed
suffixes, overflow and changed bindings before routing a real call through
the new path. Keep specialized execution engines while testing this shared
description. The audit has not established equivalence for arbitrary Python.
