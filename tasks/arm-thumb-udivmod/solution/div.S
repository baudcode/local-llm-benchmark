.syntax unified
.thumb
.text
.global udivmod
.thumb_func
udivmod:
    cmp r1, #0
    bne .L1
    mov r1, r0
    movs r0, #0
    mvns r0, r0
    bx lr
.L1:
    movs r2, #1
    movs r3, #0
    lsrs r4, r0, #1
.L2:
    cmp r4, r1
    blo .L3
    lsls r1, r1, #1
    lsls r2, r2, #1
    b .L2
.L3:
    cmp r0, r1
    blo .L4
    subs r0, r0, r1
    orrs r3, r3, r2
.L4:
    lsrs r1, r1, #1
    lsrs r2, r2, #1
    bne .L3
    mov r1, r0
    mov r0, r3
    bx lr
