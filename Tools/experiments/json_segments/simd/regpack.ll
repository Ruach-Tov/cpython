target triple = "x86_64-pc-linux-gnu"
@digits = private constant [16 x i8] c"0123456789abcdef"
define hidden i64 @emitpair(ptr %dst, i64 %start, ptr readonly %src, i64 %n, ptr readonly %map) {
entry:
  %deladdr = getelementptr i16, ptr %map, i64 127
  %del = load i16, ptr %deladdr, align 2
  %ascii = icmp ne i16 %del, 0
  br label %batch
batch:
  %vi = phi i64 [ 0, %entry], [%vn, %write]
  %vp = phi i64 [ %start, %entry], [%vpos, %write]
  %rem = sub i64 %n, %vi
  %tail = icmp ult i64 %rem, 32
  br i1 %tail, label %scalar, label %scan
scan:
  %in = getelementptr i8, ptr %src, i64 %vi
  %v = load <32 x i8>, ptr %in, align 1
  %ctrl = icmp ult <32 x i8> %v, <i8 32, i8 32, i8 32, i8 32, i8 32, i8 32, i8 32, i8 32, i8 32, i8 32, i8 32, i8 32, i8 32, i8 32, i8 32, i8 32, i8 32, i8 32, i8 32, i8 32, i8 32, i8 32, i8 32, i8 32, i8 32, i8 32, i8 32, i8 32, i8 32, i8 32, i8 32, i8 32>
  %upper = icmp ugt <32 x i8> %v, <i8 126, i8 126, i8 126, i8 126, i8 126, i8 126, i8 126, i8 126, i8 126, i8 126, i8 126, i8 126, i8 126, i8 126, i8 126, i8 126, i8 126, i8 126, i8 126, i8 126, i8 126, i8 126, i8 126, i8 126, i8 126, i8 126, i8 126, i8 126, i8 126, i8 126, i8 126, i8 126>
  %hi = select i1 %ascii, <32 x i1> %upper, <32 x i1> zeroinitializer
  %bad = or <32 x i1> %ctrl, %hi
  %m8 = icmp eq <32 x i8> %v, <i8 8, i8 8, i8 8, i8 8, i8 8, i8 8, i8 8, i8 8, i8 8, i8 8, i8 8, i8 8, i8 8, i8 8, i8 8, i8 8, i8 8, i8 8, i8 8, i8 8, i8 8, i8 8, i8 8, i8 8, i8 8, i8 8, i8 8, i8 8, i8 8, i8 8, i8 8, i8 8>
  %z8 = select <32 x i1> %m8, <32 x i8> <i8 98, i8 98, i8 98, i8 98, i8 98, i8 98, i8 98, i8 98, i8 98, i8 98, i8 98, i8 98, i8 98, i8 98, i8 98, i8 98, i8 98, i8 98, i8 98, i8 98, i8 98, i8 98, i8 98, i8 98, i8 98, i8 98, i8 98, i8 98, i8 98, i8 98, i8 98, i8 98>, <32 x i8> %v
  %m9 = icmp eq <32 x i8> %v, <i8 9, i8 9, i8 9, i8 9, i8 9, i8 9, i8 9, i8 9, i8 9, i8 9, i8 9, i8 9, i8 9, i8 9, i8 9, i8 9, i8 9, i8 9, i8 9, i8 9, i8 9, i8 9, i8 9, i8 9, i8 9, i8 9, i8 9, i8 9, i8 9, i8 9, i8 9, i8 9>
  %z9 = select <32 x i1> %m9, <32 x i8> <i8 116, i8 116, i8 116, i8 116, i8 116, i8 116, i8 116, i8 116, i8 116, i8 116, i8 116, i8 116, i8 116, i8 116, i8 116, i8 116, i8 116, i8 116, i8 116, i8 116, i8 116, i8 116, i8 116, i8 116, i8 116, i8 116, i8 116, i8 116, i8 116, i8 116, i8 116, i8 116>, <32 x i8> %z8
  %s9 = or <32 x i1> %m8, %m9
  %m10 = icmp eq <32 x i8> %v, <i8 10, i8 10, i8 10, i8 10, i8 10, i8 10, i8 10, i8 10, i8 10, i8 10, i8 10, i8 10, i8 10, i8 10, i8 10, i8 10, i8 10, i8 10, i8 10, i8 10, i8 10, i8 10, i8 10, i8 10, i8 10, i8 10, i8 10, i8 10, i8 10, i8 10, i8 10, i8 10>
  %z10 = select <32 x i1> %m10, <32 x i8> <i8 110, i8 110, i8 110, i8 110, i8 110, i8 110, i8 110, i8 110, i8 110, i8 110, i8 110, i8 110, i8 110, i8 110, i8 110, i8 110, i8 110, i8 110, i8 110, i8 110, i8 110, i8 110, i8 110, i8 110, i8 110, i8 110, i8 110, i8 110, i8 110, i8 110, i8 110, i8 110>, <32 x i8> %z9
  %s10 = or <32 x i1> %s9, %m10
  %m12 = icmp eq <32 x i8> %v, <i8 12, i8 12, i8 12, i8 12, i8 12, i8 12, i8 12, i8 12, i8 12, i8 12, i8 12, i8 12, i8 12, i8 12, i8 12, i8 12, i8 12, i8 12, i8 12, i8 12, i8 12, i8 12, i8 12, i8 12, i8 12, i8 12, i8 12, i8 12, i8 12, i8 12, i8 12, i8 12>
  %z12 = select <32 x i1> %m12, <32 x i8> <i8 102, i8 102, i8 102, i8 102, i8 102, i8 102, i8 102, i8 102, i8 102, i8 102, i8 102, i8 102, i8 102, i8 102, i8 102, i8 102, i8 102, i8 102, i8 102, i8 102, i8 102, i8 102, i8 102, i8 102, i8 102, i8 102, i8 102, i8 102, i8 102, i8 102, i8 102, i8 102>, <32 x i8> %z10
  %s12 = or <32 x i1> %s10, %m12
  %m13 = icmp eq <32 x i8> %v, <i8 13, i8 13, i8 13, i8 13, i8 13, i8 13, i8 13, i8 13, i8 13, i8 13, i8 13, i8 13, i8 13, i8 13, i8 13, i8 13, i8 13, i8 13, i8 13, i8 13, i8 13, i8 13, i8 13, i8 13, i8 13, i8 13, i8 13, i8 13, i8 13, i8 13, i8 13, i8 13>
  %z13 = select <32 x i1> %m13, <32 x i8> <i8 114, i8 114, i8 114, i8 114, i8 114, i8 114, i8 114, i8 114, i8 114, i8 114, i8 114, i8 114, i8 114, i8 114, i8 114, i8 114, i8 114, i8 114, i8 114, i8 114, i8 114, i8 114, i8 114, i8 114, i8 114, i8 114, i8 114, i8 114, i8 114, i8 114, i8 114, i8 114>, <32 x i8> %z12
  %s13 = or <32 x i1> %s12, %m13
  %m34 = icmp eq <32 x i8> %v, <i8 34, i8 34, i8 34, i8 34, i8 34, i8 34, i8 34, i8 34, i8 34, i8 34, i8 34, i8 34, i8 34, i8 34, i8 34, i8 34, i8 34, i8 34, i8 34, i8 34, i8 34, i8 34, i8 34, i8 34, i8 34, i8 34, i8 34, i8 34, i8 34, i8 34, i8 34, i8 34>
  %s34 = or <32 x i1> %s13, %m34
  %m92 = icmp eq <32 x i8> %v, <i8 92, i8 92, i8 92, i8 92, i8 92, i8 92, i8 92, i8 92, i8 92, i8 92, i8 92, i8 92, i8 92, i8 92, i8 92, i8 92, i8 92, i8 92, i8 92, i8 92, i8 92, i8 92, i8 92, i8 92, i8 92, i8 92, i8 92, i8 92, i8 92, i8 92, i8 92, i8 92>
  %s92 = or <32 x i1> %s34, %m92
  %notshort = xor <32 x i1> %s92, <i1 1, i1 1, i1 1, i1 1, i1 1, i1 1, i1 1, i1 1, i1 1, i1 1, i1 1, i1 1, i1 1, i1 1, i1 1, i1 1, i1 1, i1 1, i1 1, i1 1, i1 1, i1 1, i1 1, i1 1, i1 1, i1 1, i1 1, i1 1, i1 1, i1 1, i1 1, i1 1>
  %longmask = and <32 x i1> %bad, %notshort
  %bits = bitcast <32 x i1> %longmask to i32
  %any = icmp ne i32 %bits, 0
  br i1 %any, label %scalar, label %write
write:
  %merged = shufflevector <32 x i8> <i8 92, i8 92, i8 92, i8 92, i8 92, i8 92, i8 92, i8 92, i8 92, i8 92, i8 92, i8 92, i8 92, i8 92, i8 92, i8 92, i8 92, i8 92, i8 92, i8 92, i8 92, i8 92, i8 92, i8 92, i8 92, i8 92, i8 92, i8 92, i8 92, i8 92, i8 92, i8 92>, <32 x i8> %z13, <64 x i32> <i32 0, i32 32, i32 1, i32 33, i32 2, i32 34, i32 3, i32 35, i32 4, i32 36, i32 5, i32 37, i32 6, i32 38, i32 7, i32 39, i32 8, i32 40, i32 9, i32 41, i32 10, i32 42, i32 11, i32 43, i32 12, i32 44, i32 13, i32 45, i32 14, i32 46, i32 15, i32 47, i32 16, i32 48, i32 17, i32 49, i32 18, i32 50, i32 19, i32 51, i32 20, i32 52, i32 21, i32 53, i32 22, i32 54, i32 23, i32 55, i32 24, i32 56, i32 25, i32 57, i32 26, i32 58, i32 27, i32 59, i32 28, i32 60, i32 29, i32 61, i32 30, i32 62, i32 31, i32 63>
  %mb = bitcast <32 x i1> %s92 to i32
  %mb64 = zext i32 %mb to i64
  %even = call i64 @llvm.x86.bmi.pdep.64(i64 %mb64, i64 6148914691236517205)
  %kb = or i64 %even, -6148914691236517206
  %keep = bitcast i64 %kb to <64 x i1>
  %d = getelementptr i8, ptr %dst, i64 %vp
  %packed = call <64 x i8> @llvm.x86.avx512.mask.compress.v64i8(<64 x i8> %merged, <64 x i8> zeroinitializer, <64 x i1> %keep)
  %count = call i64 @llvm.ctpop.i64(i64 %kb)
  %shift = sub i64 64, %count
  %lowmask = lshr i64 -1, %shift
  %storemask = bitcast i64 %lowmask to <64 x i1>
  call void @llvm.masked.store.v64i8.p0(<64 x i8> %packed, ptr %d, i32 1, <64 x i1> %storemask)
  %vpos = add i64 %vp, %count
  %vn = add i64 %vi, 32
  br label %batch
scalar:
  br label %loop
loop:
  %i = phi i64 [%vi, %scalar], [%next, %advance]
  %pos = phi i64 [%vp, %scalar], [%newpos, %advance]
  %done = icmp eq i64 %i, %n
  br i1 %done, label %end, label %read
read:
  %addr = getelementptr i8, ptr %src, i64 %i
  %c = load i8, ptr %addr
  %idx = zext i8 %c to i64
  %slot = getelementptr i16, ptr %map, i64 %idx
  %pair = load i16, ptr %slot, align 2
  %out = getelementptr i8, ptr %dst, i64 %pos
  %ordinary = icmp eq i16 %pair, 0
  br i1 %ordinary, label %literal, label %escape, !prof !0
literal:
  store i8 %c, ptr %out
  br label %advance
escape:
  %long = icmp eq i16 %pair, 1
  br i1 %long, label %hex, label %short, !prof !1
short:
  store i16 %pair, ptr %out, align 1
  br label %advance
hex:
  %high = lshr i64 %idx, 4
  %low = and i64 %idx, 15
  %ah = getelementptr i8, ptr @digits, i64 %high
  %al = getelementptr i8, ptr @digits, i64 %low
  %h = load i8, ptr %ah
  %l = load i8, ptr %al
  %o1 = getelementptr i8, ptr %out, i64 1
  %o2 = getelementptr i8, ptr %out, i64 2
  %o3 = getelementptr i8, ptr %out, i64 3
  %o4 = getelementptr i8, ptr %out, i64 4
  %o5 = getelementptr i8, ptr %out, i64 5
  store i8 92, ptr %out
  store i8 117, ptr %o1
  store i8 48, ptr %o2
  store i8 48, ptr %o3
  store i8 %h, ptr %o4
  store i8 %l, ptr %o5
  br label %advance
advance:
  %len = phi i64 [1, %literal], [2, %short], [6, %hex]
  %newpos = add i64 %pos, %len
  %next = add i64 %i, 1
  br label %loop
end:
  ret i64 %pos
}
!0 = !{!"branch_weights", i32 95, i32 5}
!1 = !{!"branch_weights", i32 1, i32 99}
declare void @llvm.masked.compressstore.v64i8(<64 x i8>, ptr, <64 x i1>)
declare i64 @llvm.ctpop.i64(i64)
declare i64 @llvm.x86.bmi.pdep.64(i64,i64)
declare <64 x i8> @llvm.x86.avx512.mask.compress.v64i8(<64 x i8>, <64 x i8>, <64 x i1>)
declare void @llvm.masked.store.v64i8.p0(<64 x i8>, ptr, i32 immarg, <64 x i1>)
