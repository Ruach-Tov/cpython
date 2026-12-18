"""Use the public decoder for framing and a private scanner for selected rows."""
from functools import partial
from json import JSONDecoder

from . import _unified


def decoder_for(program, **options):
    decoder = JSONDecoder()
    decoder.scan_once = partial(_unified.make_scanner(decoder),
                                _demand=program, **options)
    return decoder
