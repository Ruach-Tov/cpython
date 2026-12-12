import os, random, signal, socket, tempfile, threading, sys
from streamio import send, try_stream
from utf8check import reference, result

rng = random.Random(794)
count = 0
with tempfile.TemporaryFile() as file:
    fd = file.fileno()
    def check(x, cap=1024):
        global count
        file.seek(0)
        file.truncate()
        assert try_stream(fd, x, cap)
        file.seek(0)
        assert file.read() == reference(x)
        count += 1

    check({})
    for n in (15,16,17,63,64,65,1023,1024,1025,2047,4096,65536):
        for c in ('\0','\n','"','\\','\x7f','é','漢','🐈'):
            check({'a':'x'*n+c+'y'*1024,c:c*n})
    for i in range(1200):
        s = ''.join(rng.choices('a\\b"\0\n\x1f\x7f漢é🐈', k=rng.randrange(3000)))
        check({'q'*1024:s, 'b':'x'*1024+'\t'+'y'*2048}, rng.choice([1024,1025,4096,65536]))
    check({str(i):'x'*4096 for i in range(128)})
    check({'a':('b'*1024+'\0')*500})
    check({'a':''.join(chr(i) for i in range(0x110000) if not 0xd800<=i<=0xdfff)})
    class S(str): pass
    class D(dict): pass
    for x in (D(a='x'), {'b':S('x')}, {str(i):'x' for i in range(129)},
              {'a':1}, [1], {'a':'x'*100000,'b':'🐈'*32+'\ud800'+'z'*40},
              {'a':'x'*100000,'b':'a'*1024+'\udfff'}):
        file.seek(0)
        file.truncate()
        assert not try_stream(fd,x)
        assert file.tell()==0
        def fallback(x):
            send(fd,x)
            file.seek(0)
            return file.read()
        assert result(fallback,x)==result(reference,x)
    for cap in (0,1023,1048577):
        try: try_stream(fd,{},cap)
        except ValueError: pass
        else: raise AssertionError

# A small socket buffer forces blocking. Interrupt the sender after some
# bytes arrive and drop all references from the input during the send.
x = dict(a='x'*2000000, b='🐈'*120000, c='z'*100000)
ref = reference(x)
tx,rx = socket.socketpair()
tx.setsockopt(socket.SOL_SOCKET,socket.SO_SNDBUF,4096)
got = bytearray()
def consume():
    got.extend(rx.recv(256))
    x.clear()
    os.kill(os.getpid(),signal.SIGUSR1)
    while data := rx.recv(8192):
        got.extend(data)
signal.signal(signal.SIGUSR1,lambda *args: None)
thread = threading.Thread(target=consume)
thread.start()
try:
    assert try_stream(tx.fileno(),x,4096)
finally:
    tx.close()
    thread.join()
    rx.close()
assert got==ref and not x
s = 'a'*rng.randrange(5000,6000)
before = sys.getrefcount(s)
try: send(-1,dict(a=s))
except OSError: pass
else: raise AssertionError
assert sys.getrefcount(s)==before
print(count,'exact cases passed plus fallback, mutation, interruption and error checks')
