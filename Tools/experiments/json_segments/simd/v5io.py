"""Explicit v5 entry points for the private GIL-only benchmark extension."""
import json
import os
from check import load

encoder = load('split')
try_stream = encoder.try_stream

def encode(obj):
    data = encoder.try_utf8(obj)
    if data is None:
        return json.dumps(obj, ensure_ascii=False).encode('utf-8')
    return data

def send(fd, obj, capacity=65536):
    """Blocking, exclusive stream. Propagate errors after any partial send."""
    if try_stream(fd, obj, capacity):
        return
    remaining = memoryview(encode(obj))
    while remaining:
        written = os.write(fd, remaining)
        if written == 0:
            raise OSError('write made no progress')
        remaining = remaining[written:]
