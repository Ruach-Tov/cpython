"""Extend the frozen suite's monitoring pass with the three indexed opcodes."""
from pathlib import Path

script = Path(__file__).resolve().parents[1] / 'baseline' / 'profile_sites.py'
source = script.read_text()
needle = "'WEAVE_FIELD', 'BUILD_WEAVE'"
assert source.count(needle) == 1
source = source.replace(needle, needle + ", 'WEAVE_SUBSCR', 'WEAVE_SAVE', 'WEAVE_REUSE'")
exec(compile(source, str(script), 'exec'), {'__file__': str(script), '__name__': '__main__'})
