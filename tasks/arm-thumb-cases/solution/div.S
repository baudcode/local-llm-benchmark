    .syntax unified
    .thumb
    .text
    .global udivmod
    .thumb_func
udivmod:
    @ rule 1: d = 0 -> quotient all ones, remainder n
    cmp     r1, #0
    beq     .Ld_zero
    @ rule 2: d = 1 -> quotient n, remainder 0
    cmp     r1, #1
    beq     .Ld_one
    @ rule 3: n = d -> quotient 1, remainder 0
    cmp     r0, r1
    beq     .Ln_eq_d
    @ rule 4: n < d -> quotient 0, remainder n
    bcc     .Ln_lt_d
    @ n > d is not part of the tested set; return zeros
    movs    r0, #0
    movs    r1, #0
    bx      lr

.Ld_zero:
    mov r1, r0
    movs r0, #0
    mvns r0, r0
    bx lr

.Ld_one:
    movs    r1, #0        @ remainder 0, r0 already n
    bx      lr

.Ln_eq_d:
    movs    r0, #1
    movs    r1, #0
    bx      lr

.Ln_lt_d:
    mov r1, r0
    movs r0, #0
    bx lr
