import importlib.util, json, json.encoder as e, pathlib
spec = importlib.util.spec_from_file_location('_json', pathlib.Path(__file__).with_name('v5.so'))
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)
stock = (e.c_make_encoder, e.encode_basestring, e.encode_basestring_ascii)

def switch(v5):
    e.c_make_encoder, e.encode_basestring, e.encode_basestring_ascii = (mod.make_encoder, mod.encode_basestring, mod.encode_basestring_ascii) if v5 else stock
if __name__ == '__main__':
    switch(True)
    print(json.dumps({'abc': [1, '👀', True]}), mod.__file__)
