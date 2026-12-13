; Linux x86-64, Span64 and Dirty64 are pairs of 64-bit words.
; len is in [1,64]. A masked-off lane receives an ordinary ASCII byte.
target triple = "x86_64-pc-linux-gnu"
declare <64 x i8> @llvm.masked.load.v64i8.p0(ptr, i32 immarg, <64 x i1>, <64 x i8>)
declare i64 @llvm.ctpop.i64(i64)

define hidden i64 @batch_masks(ptr readonly %spans, i64 %n, ptr %hits, ptr %extra) nounwind {
entry:
  %space = shufflevector <64 x i8> insertelement (<64 x i8> poison, i8 32, i32 0), <64 x i8> poison, <64 x i32> zeroinitializer
  %quote = shufflevector <64 x i8> insertelement (<64 x i8> poison, i8 34, i32 0), <64 x i8> poison, <64 x i32> zeroinitializer
  %slash = shufflevector <64 x i8> insertelement (<64 x i8> poison, i8 92, i32 0), <64 x i8> poison, <64 x i32> zeroinitializer
  %fill = shufflevector <64 x i8> insertelement (<64 x i8> poison, i8 65, i32 0), <64 x i8> poison, <64 x i32> zeroinitializer
  %eight = shufflevector <64 x i8> insertelement (<64 x i8> poison, i8 8, i32 0), <64 x i8> poison, <64 x i32> zeroinitializer
  %six = shufflevector <64 x i8> insertelement (<64 x i8> poison, i8 6, i32 0), <64 x i8> poison, <64 x i32> zeroinitializer
  %vt = shufflevector <64 x i8> insertelement (<64 x i8> poison, i8 11, i32 0), <64 x i8> poison, <64 x i32> zeroinitializer
  br label %loop
loop:
  %i = phi i64 [0, %entry], [%next, %step]
  %used = phi i64 [0, %entry], [%u, %step]
  %sum = phi i64 [0, %entry], [%s, %step]
  %end = icmp eq i64 %i, %n
  br i1 %end, label %done, label %scan
scan:
  %idx = shl i64 %i, 1
  %a = getelementptr i64, ptr %spans, i64 %idx
  %b = getelementptr i64, ptr %a, i64 1
  %p = load ptr, ptr %a
  %len = load i64, ptr %b
  %shift = sub i64 64, %len
  %mask = lshr i64 -1, %shift
  %lanes = bitcast i64 %mask to <64 x i1>
  %v = call <64 x i8> @llvm.masked.load.v64i8.p0(ptr %p, i32 1, <64 x i1> %lanes, <64 x i8> %fill)
  %low = icmp ult <64 x i8> %v, %space
  %q = icmp eq <64 x i8> %v, %quote
  %r = icmp eq <64 x i8> %v, %slash
  %punct = or <64 x i1> %q, %r
  %all = or <64 x i1> %low, %punct
  %bits = bitcast <64 x i1> %all to i64
  %clean = icmp eq i64 %bits, 0
  br i1 %clean, label %step, label %dirty
dirty:
  %off = sub <64 x i8> %v, %eight
  %range = icmp ult <64 x i8> %off, %six
  %except = icmp eq <64 x i8> %v, %vt
  %named = xor <64 x i1> %range, %except
  %hex = xor <64 x i1> %low, %named
  %h = bitcast <64 x i1> %hex to i64
  %has = icmp ne i64 %h, 0
  %flag = zext i1 %has to i64
  %key = or i64 %idx, %flag
  %j = shl i64 %used, 1
  %slot = getelementptr i64, ptr %hits, i64 %j
  %slot2 = getelementptr i64, ptr %slot, i64 1
  store i64 %key, ptr %slot
  store i64 %bits, ptr %slot2
  %inc = add i64 %used, 1
  %count = call i64 @llvm.ctpop.i64(i64 %bits)
  %hexcount = call i64 @llvm.ctpop.i64(i64 %h)
  %add = shl i64 %hexcount, 2
  %growth = add i64 %count, %add
  %total = add i64 %sum, %growth
  br label %step
step:
  %u = phi i64 [%used, %scan], [%inc, %dirty]
  %s = phi i64 [%sum, %scan], [%total, %dirty]
  %next = add i64 %i, 1
  br label %loop
done:
  store i64 %sum, ptr %extra
  ret i64 %used
}
