; Optional leaf for comparison with the C json_prefix function.
; Inspect only complete 64-byte blocks. Return the byte offset of the
; first interesting block or the start of the untested scalar tail.
target triple = "x86_64-pc-linux-gnu"
define hidden i64 @json_prefix(ptr nocapture readonly %p, i64 %n) nounwind {
entry:
  %limit = and i64 %n, -64
  %space = shufflevector <64 x i8> insertelement (<64 x i8> poison, i8 32, i32 0), <64 x i8> poison, <64 x i32> zeroinitializer
  %quote = shufflevector <64 x i8> insertelement (<64 x i8> poison, i8 34, i32 0), <64 x i8> poison, <64 x i32> zeroinitializer
  %slash = shufflevector <64 x i8> insertelement (<64 x i8> poison, i8 92, i32 0), <64 x i8> poison, <64 x i32> zeroinitializer
  br label %loop
loop:
  %i = phi i64 [0, %entry], [%next, %scan]
  %end = icmp eq i64 %i, %limit
  br i1 %end, label %done, label %scan
scan:
  %ptr = getelementptr i8, ptr %p, i64 %i
  %v = load <64 x i8>, ptr %ptr, align 1
  %a = icmp ult <64 x i8> %v, %space
  %b = icmp eq <64 x i8> %v, %quote
  %c = icmp eq <64 x i8> %v, %slash
  %ab = or <64 x i1> %a, %b
  %all = or <64 x i1> %ab, %c
  %bits = bitcast <64 x i1> %all to i64
  %clean = icmp eq i64 %bits, 0
  %next = add nuw i64 %i, 64
  br i1 %clean, label %loop, label %done
done:
  ret i64 %i
}
