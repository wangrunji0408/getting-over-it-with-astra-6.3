// FixedUpdate sampler. x19 is the controller. Preserve callee-saved registers.
// The two FILE pointers live in the final unused zero-fill page of __DATA.
.text
stp x20,x30,[sp,#128]
adrp x20,#0x584000
str xzr,[sp,#24]
ldr x3,[x20]
cbnz x3,readAction
adr x0,req
adr x1,rb
brk #1
.ifdef STREAM
cbz x0,streamIdle
.else
cbz x0,exitRead
.endif
str x0,[x20]
adr x0,req
brk #4
adr x0,part
adr x1,wb
brk #1
str x0,[x20,#8]
cbz x0,abort
ldr x3,[x20]
add x0,sp,#152
mov x1,#4
mov x2,#1
brk #2
cbz x0,endBatch
ldr s0,[sp,#152]
fmov s1,#1.0
fcmp s0,s1
b.lt endBatch
mov w8,#0x43800000
fmov s1,w8
fcmp s0,s1
b.gt endBatch
mov x0,#0
brk #17
ldr x3,[x20]
readAction:
.ifdef STREAM
ldr x3,[x20,#8]
mov x0,sp
mov x1,#128
mov x2,#1
brk #14
ldr x0,[x20,#8]
brk #19
ldr x3,[x20]
.endif
add x0,sp,#24
mov x1,#8
mov x2,#1
brk #2
cbnz x0,exitRead
endBatch:
str xzr,[sp,#24]
ldr x0,[x20,#8]
brk #3
adr x0,part
adr x1,result
brk #15
abort:
ldr x0,[x20]
brk #3
stp xzr,xzr,[x20]
fmov s0,#1.0
mov x0,#0
brk #17
exitRead:
ldp x20,x30,[sp,#128]
ret
.ifdef STREAM
streamIdle:
ldp x20,x30,[sp,#128]
b idle
.else
.p2align 8
// Emit the raw 128-byte pre-action record for each requested step.
adrp x8,#0x584000
ldr x3,[x8,#8]
cbz x3,idle
str x30,[sp,#144]
mov x0,sp
mov x1,#128
mov x2,#1
brk #14
ldr x30,[sp,#144]
ret
.endif
idle:
str x30,[sp,#144]
adr x0,heartbeat
adr x1,wb
brk #1
cbz x0,done
str x0,[sp,#128]
mov x3,x0
mov x0,sp
mov x1,#128
mov x2,#1
brk #14
ldr x0,[sp,#128]
brk #3
done:
ldr x30,[sp,#144]
ret
rb: .asciz "rb"
wb: .asciz "wb"
req: .asciz "@ROOT@/batch.req"
part: .asciz "@ROOT@/batch.part"
result: .asciz "@ROOT@/batch.out"
heartbeat: .asciz "@ROOT@/idle.bin"
