"""Experiment only. Install before timing, never during concurrent calls."""
import importlib.util
import inspect
import json
import textwrap
import _json

def load(path):
    spec = importlib.util.spec_from_file_location('_json', path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m

ctor = load('./ctor.so')
prepared = load('./prepared.so')
modules = dict(stock=_json, ctor=ctor, direct=prepared, reuse=prepared)
methods = {}

def configure(e):
    cls = e.JSONEncoder
    old = cls.iterencode
    source = textwrap.dedent(inspect.getsource(old))
    start = '        _iterencode = c_make_encoder('
    assert source.count(start) == 1
    source = source.replace(start, '''        if c_make_encoder is _prepared_type:
            return _prepared_run(
                o, markers, self.default, _encoder, indent,
                self.key_separator, self.item_separator, self.sort_keys,
                self.skipkeys, self.allow_nan)
''' + start)
    e._prepared_type = prepared.make_encoder
    e._prepared_run = prepared.make_encoder(
        None, None, prepared.encode_basestring_ascii, None,
        cls.key_separator, cls.item_separator, False, False, True)._run_prepared
    local = {}
    exec(compile(source, '<prepared encoder>', 'exec'), vars(e), local)
    methods[e] = old, local['iterencode']

def select(name, e=json.encoder):
    if e not in methods:
        configure(e)
    m = modules[name]
    e.c_make_encoder = m.make_encoder
    e.encode_basestring = e.c_encode_basestring = m.encode_basestring
    e.encode_basestring_ascii = e.c_encode_basestring_ascii = m.encode_basestring_ascii
    e.JSONEncoder.iterencode = methods[e][name=='reuse']
