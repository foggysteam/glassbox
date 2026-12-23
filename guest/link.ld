OUTPUT_ARCH(riscv)
ENTRY(_start)

SECTIONS
{
  . = 0x80000000;
  .text : { *(.text.start) *(.text .text.*) }
  .rodata : ALIGN(16) { *(.rodata .rodata.* .srodata .srodata.*) }
  .data : ALIGN(16) { *(.data .data.* .sdata .sdata.*) }
  .bss : ALIGN(16) { *(.bss .bss.* .sbss .sbss.* COMMON) }
  . = ALIGN(16);
  /* Room for the stack, which grows down. */
  stack_top = . + 1M;
}
