"""Generate an optional LLVM comparator for the scaled midpoint products."""
from pathlib import Path
import subprocess as sp
ir = """; Two 64-bit limbs form M. The center and both neighbors fit 56 bits.
define void @interval(i64 %v, i64 %high, i64 %low, i64 %step, ptr %out) {
  %h = zext i64 %high to i192
  %hs = shl nuw i192 %h, 64
  %l = zext i64 %low to i192
  %m = or i192 %hs, %l
  %n = trunc i64 %v to i56
  %center = zext i56 %n to i192
  %twice = shl nuw i192 %m, 1
  %delta = shl nuw i64 %step, 1
  %wide = zext i64 %delta to i192
  %offset = mul nuw i192 %m, %wide
  %product = mul nuw i192 %center, %m
  %left = sub nuw i192 %product, %twice
  %right = add nuw i192 %product, %offset
  %a = sub nuw i192 %center, 2
  %b = add nuw i192 %center, %wide
"""
for i,(v,x) in enumerate([('left','a'),('right','b'),('product','center')]):
    ir+=f"""  %r{i} = and i192 %{v}, {(1<<124)-1}
  %exact{i} = icmp ule i192 %r{i}, %{x}
  %bit{i} = zext i1 %exact{i} to i64
  %q{i} = lshr i192 %{v}, 124
  %floor{i} = trunc i192 %q{i} to i64
  %p{i} = getelementptr i64, ptr %out, i64 {2*i}
  %e{i} = getelementptr i64, ptr %out, i64 {2*i+1}
  store i64 %floor{i}, ptr %p{i}
  store i64 %bit{i}, ptr %e{i}
"""
Path('interval.ll').write_text(ir+'  ret void\n}\n')
# Reuse the milestone's LLVM C API setup, without building the encoder.
setup=Path('build.py').read_text().split('from build_compat import')[0]
exec(setup.replace('regpack.ll','interval.ll').replace('regpack.o','interval.o'))
s=Path('decimal_c.c').read_text()
a=s.index('    Scaled left=')
b=s.index('    // Divide by four',a)
s=s[:a]+'''    extern void interval(uint64_t,uint64_t,uint64_t,uint64_t,uint64_t *);
    uint64_t res[6];
    interval(center,s->high,s->low,step,res);
    Scaled left={res[0],(int)res[1]},right={res[2],(int)res[3]};
'''+s[b:]
s=s.replace('Scaled value=scale(center,s);','Scaled value={res[4],(int)res[5]};')
Path('irdecimal.c').write_text(s)
sp.run(['gcc','-std=c11','-O3','-shared','-fPIC','irdecimal.c','interval.o','cnum.o','regpack.o','-o','irdecimal.so'],check=True)
