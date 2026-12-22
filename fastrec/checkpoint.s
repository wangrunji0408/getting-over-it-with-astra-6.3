// LateUpdate: read one request and resume the original function.
// x19 = Saviour, x20 = file, x21 = length, x22 = response pointer.
.text
stp x29,x30,[sp,#-64]!
mov x29,sp
stp x19,x20,[sp,#16]
stp x21,x22,[sp,#32]
mov x19,x0
adr x0,request
adr x1,rbmode
brk #1
cbz x0,finish
mov x20,x0
sub sp,sp,#2,lsl #12
mov x0,sp
mov x1,#1
mov x2,#8192
mov x3,x20
brk #2
mov x21,x0
mov x0,x20
brk #3
adr x0,request
brk #4
cbnz w0,cleanup
ldr x8,[x19,#0x98]
cbz x8,cleanup
ldr x8,[x19,#0xb0]
cbnz x8,cleanup
cmp x21,#5
b.ne notRate
ldrb w8,[sp]
cmp w8,#84
b.ne cleanup
ldur w8,[sp,#1]
cmp w8,#30
b.lo cleanup
cmp w8,#480
b.hi cleanup
ucvtf s1,w8
fmov s0,#1.0
fdiv s0,s0,s1
mov x0,#0
brk #18
b success
notRate:
cmp x21,#1
b.ne restore
ldrb w8,[sp]
cmp w8,#83
b.ne cleanup
ldr x20,[x19,#0xc8]
mov x0,x19
mov w1,#0
mov w2,#1
brk #5
ldr x22,[x19,#0xc8]
cbz x22,cleanup
cmp x22,x20
b.eq cleanup
ldr w21,[x22,#16]
lsl x21,x21,#1
add x22,x22,#20
b reply
restore:
cmp x21,#512
b.lo cleanup
cmp x21,#8192
b.hs cleanup
tbnz w21,#0,cleanup
ldrh w8,[sp]
cmp w8,#60
b.ne cleanup
mov x0,sp
lsr x1,x21,#1
brk #6
mov x20,x0
// StringReader type metadata at 0x27cede8
adrp x0,#0x193000
add x0,x0,#0xde8
mov x21,x0
brk #7
ldr x0,[x21]
brk #8
mov x21,x0
mov x1,x20
mov x2,#0
brk #9
ldr x0,[x19,#0x98]
mov x1,x21
mov x2,#0
brk #10
cbz x0,cleanup
mov x20,x0
mov x0,x19
brk #11
mov x1,x0
mov x0,x20
brk #12
tbz w0,#0,cleanup
mov x0,x19
mov x1,x20
brk #13
tbz w0,#0,cleanup
success:
adr x22,ok
mov x21,#2
reply:
adr x0,tmp
adr x1,wbmode
brk #1
cbz x0,cleanup
mov x20,x0
mov x3,x0
mov x0,x22
mov x1,#1
mov x2,x21
brk #14
mov x0,x20
brk #3
adr x0,tmp
adr x1,ack
brk #15
cleanup:
add sp,sp,#2,lsl #12
finish:
mov x0,x19
ldp x21,x22,[sp,#32]
ldp x19,x20,[sp,#16]
ldp x29,x30,[sp],#64
ldrb w8,[x0,#0xd0]
brk #16
ok: .ascii "OK"
rbmode: .asciz "rb"
wbmode: .asciz "wb"
request: .asciz "@ROOT@/checkpoint.req"
tmp: .asciz "@ROOT@/checkpoint.part"
ack: .asciz "@ROOT@/checkpoint.ack"
