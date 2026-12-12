import json,sys,random,importlib.util
def load(path):
    spec=importlib.util.spec_from_file_location('_json','./'+path+'.so')
    mod=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod
def switch(mod):
    e=json.encoder
    e.c_make_encoder=mod.make_encoder
    e.encode_basestring_ascii=mod.encode_basestring_ascii
    e.encode_basestring=mod.encode_basestring
