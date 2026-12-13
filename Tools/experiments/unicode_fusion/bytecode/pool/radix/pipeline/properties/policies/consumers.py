"""Opt-in adapters for the pinned ensemble, with ordinary library fallbacks."""
import markupsafe
from rich.control import strip_control_codes
from _properties import policy, translator

html = policy("&<>\"'")
controls = policy("\a\b\v\f\r")
_default_table, = strip_control_codes.__defaults__


def escape(s, /):
    if html(s):
        # Preserve the Markup subclass even when escape is the identity.
        return markupsafe.Markup(str(s))
    return markupsafe.escape(s)


def strip(text, _translate_table=_default_table):
    if controls(text, _translate_table):
        return text
    return strip_control_codes(text, _translate_table)

# Only for unary call sites with the pinned default table.
translate = translator(controls, _default_table)
