"""Compare encoder extensions with alternating execution order."""
import argparse
import gc
import importlib.util
import json
import random
import statistics
import time


def payload(case, count=2048):
    if case == 'small':
        return ['line\n' + str(i) for i in range(16384)]
    if case == 'mixed':
        return ['a'*4096+'\n'] + [str(i).zfill(256) for i in range(32768)]
    if case == 'repeated':
        return ['a' * 4095 + '\n'] * count
    if case == "ascii":
        return payload("sparse", count)
    if case == "wide":
        return payload('sparse', count) + ['🐈']
    if case == "latin":
        return [str(i).zfill(8) + ("é"*63 + "\\n")*64 for i in range(count)]
    if case == "clean":
        return [str(i).zfill(4096) for i in range(count)]
    block = {'sparse': 'a'*4095+'\n', 'medium': ('a'*63+'\n')*64,
             'dense': 'a\n'*2048, 'unicode': ('猫🐈'+'a'*62)*64,
             'control': ('x'*63+'\x00')*64}[case]
    return [str(i).zfill(8) + block[8:] for i in range(count)]


def load(path):
    spec = importlib.util.spec_from_file_location('_json', path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def encode(mod, data, ascii_only):
    quote = mod.encode_basestring_ascii if ascii_only else mod.encode_basestring
    return mod.make_encoder({}, None, quote, None, ': ', ', ', False, False, True)(data, 0)[0]


CASES = ['repeated', 'sparse', 'medium', 'dense', 'unicode', 'control',
         'wide', 'ascii', 'latin', 'clean', 'mixed', 'small']
