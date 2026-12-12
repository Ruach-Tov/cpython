"""Blocking stream with exclusive writer. Never replay after an I/O error."""
from check import load
from utf8check import encode
from gatherio import write_all

try_stream = load('serialvec').try_stream

def send(fd, x, capacity=65536):
    if not try_stream(fd, x, capacity):
        write_all(fd, [encode(x)])
