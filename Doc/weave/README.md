# Weave research compendium

New to Weave? Start with the user’s guide in [PDF](Weave-Users-Guide.pdf)
or [Markdown](Weave-Users-Guide.md). The 31-page guide covers the five script demos,
JSON and Unicode, record processing, exact arithmetic and loop optimization.
The performance appendix compares seven results from the benchmark suites.

Ruach Tov Collective plans to publish these studies together as a compendium
of the Weave project. The chapters are review drafts. Each stands on its own,
with links to the experiments behind its claims.

## Reading order

The first three chapters follow a single question through three experiments.
If a compiler knows two ways to compute an answer, how should it choose?

1. **When an intermediate value can disappear** · [Read online](Weave.md) · [PDF](Weave.pdf)
   Cancelling a division and a multiplication leaves an obligation to check
   the divisor. Changing the numerator by one shows why eliminating the
   same two operations can have very different effects on runtime.

2. **When More Arithmetic Costs Less** · [Read online](When-More-Arithmetic-Costs-Less.md) · [PDF](When-More-Arithmetic-Costs-Less.pdf)
   Expanding a product can keep intermediate coefficients small enough for
   native arithmetic. Signed zero shows where an algebraic identity alone
   falls short of a proof.

3. **The Cost of Choosing** · [Read online](The-Cost-of-Choosing.md) · [PDF](The-Cost-of-Choosing.pdf)
   A profile revealed that the input validator had already parsed the
   operands. Reusing them changed how much the compiler could afford to
   spend searching for a better expression.

These experiments use Weave’s opt-in exact arithmetic in a research fork of
CPython. The reported timings compare specific execution plans on the
described workloads. For code, measurements and reproduction instructions,
start with the [Weave Core experiment index](../../Tools/experiments/weave_core/README.md).

## Publication plan

We plan to open the volume with the JSON serialization experiments that
led us to defer string construction. Subsequent chapters will follow how
the same idea shaped string formatting, selective input processing and
the arithmetic studies collected here.

Each chapter will trace a question from a worked example through the
implementation, measurements and limits of the result. We will retain the
counterexamples and regressions that changed our understanding, along with
references to prior work and the specific revisions used for measurement.

Before publication, we plan to check the results against the archived
experiments, reconcile notation across chapters and assemble a single
volume with a shared bibliography. The individual Markdown sources and
PDFs will remain available here.
