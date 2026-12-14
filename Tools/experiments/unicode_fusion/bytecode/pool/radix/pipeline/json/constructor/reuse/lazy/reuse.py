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
modules = dict(stock=_json, ctor=ctor, direct=prepared, reuse=prepared, lazy=prepared)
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
    template = e._prepared_run.__self__
    e._lazy_run = template._run_lazy

    lazy = source.replace("    if self.check_circular:", """    if _one_shot is True and c_make_encoder is _prepared_type:
        result = _lazy_run(self, o, encode_basestring_ascii)
        if result is not None:
            return result
    if self.check_circular:""", 1)
    ns = {}
    exec(compile(lazy, '<lazy encoder>', 'exec'), vars(e), ns)
    methods[e] = old, local['iterencode'], ns['iterencode']

def select(name, e=json.encoder, owner=None):
    if e not in methods:
        configure(e)
    m = modules[name]
    e.c_make_encoder = m.make_encoder
    e.encode_basestring = e.c_encode_basestring = m.encode_basestring
    e.encode_basestring_ascii = e.c_encode_basestring_ascii = m.encode_basestring_ascii
    fn = methods[e][{'reuse':1,'lazy':2}.get(name,0)]
    if e.JSONEncoder.iterencode is not fn:
        e.JSONEncoder.iterencode = fn
        if name == 'lazy':
            target = json._default_encoder if owner is None else owner
            e._armed = e._prepared_run.__self__._arm(target)
