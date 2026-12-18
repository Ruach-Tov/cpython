"""Private entry points for the optional, in-tree Weave Core build.

A plan description is independent of execution. Importing this module
does not load the record readers, rational interpreter or native modules.
"""


def _backend():
    try:
        import _weave_core
    except ModuleNotFoundError as exc:
        if exc.name != "_weave_core":
            raise
        raise ModuleNotFoundError(
            "Core is optional. From the fork root run "
            "bash Tools/experiments/weave_core/build_unified.sh",
            name="_weave_core",
        ) from None
    return _weave_core


def compile(expression, *, label="total"):
    """Compile an integer expression for subsequent source and sink binding."""
    _backend()
    from _weave_core import weave
    return weave.compile(expression, label=label)


def compile_numeric(expression, *, policy=None, destination="str"):
    """Build a numeric plan without loading the record adapters."""
    _backend()
    from _weave_core import numeric_plan
    return numeric_plan.compile_numeric(expression, policy=policy,
                                        destination=destination)


def explain(plan):
    """Describe a compiled record plan, binding or numeric plan without running it."""
    _backend()
    import sys
    numeric = sys.modules.get("_weave_core.numeric_plan")
    if numeric is not None and isinstance(plan, numeric.Numeric):
        return plan.explain()
    from _weave_core import weave
    return weave.explain(plan)
