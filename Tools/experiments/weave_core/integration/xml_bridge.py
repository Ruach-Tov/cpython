"""Test-only adapter for the separate ElementTree extension instance."""
from xml.etree import ElementTree as ET

from _weave_trial import _elementtree


def parse(doc, parser):
    try:
        return ET.fromstring(doc, parser=parser)
    except _elementtree.ParseError as error:
        public = ET.ParseError(*error.args)
        for name in ("code", "position"):
            if hasattr(error, name):
                setattr(public, name, getattr(error, name))
        raise public from None
