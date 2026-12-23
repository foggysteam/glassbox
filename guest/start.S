// Runs main, then exits with what it returned. RAM starts zeroed, so .bss already is. The machine
// starts with the address of the program's data in a0 and its length in a1, which main gets.

  .section .text.start
  .globl _start
_start:
  la sp, stack_top
  call main
  li a7, 93
  ecall

// int write(int file, const void *bytes, unsigned length)
  .text
  .globl write
write:
  li a7, 64
  ecall
  ret

// unsigned show(const unsigned *pixels, unsigned width, unsigned height, unsigned rate)
// Shows a picture, `rate` of them a second, and gives the keys that are down.
  .globl show
show:
  li a7, 1000
  ecall
  ret
