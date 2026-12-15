.syntax unified
.thumb
.text
.global udivmod
.thumb_func
udivmod:
    movs r2, #1
    lsrs r4, r0, #1
.L1:
    cmp r4, r1
    blo .L2
    lsls r1, r1, #1
    lsls r2, r2, #1
    b .L1
.L2:
    mov r0, r1
    mov r1, r2
    bx lr
