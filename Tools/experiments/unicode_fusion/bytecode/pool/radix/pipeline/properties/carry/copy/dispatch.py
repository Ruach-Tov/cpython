"""One-policy follow-up. Same paired protocol with additional input shapes."""
import sys
import bench

def cases():
    for name,fields in bench.cases():
        yield name,fields
    for n in (512,1023,1025,2047,2048,2049,8192,16384):
        yield 'size'+str(n), ('v'*n,'x')
    for k in (3,4,8,9,16):
        yield 'parts'+str(k), ('x',)* (k-1)+('w'*4096,)
    yield 'middle', ('a'*2048+'&'+'b'*2047,'b')
    yield 'separator', ('a','b')
    yield 'prefix', ('&','a'*4096)

if __name__=='__main__':
    bench.worker(*map(int,sys.argv[1:]),dispatch=True,inputs=cases) if len(sys.argv)>1 else bench.report()
