OUTPUT_ARCH(riscv)
ENTRY(_start)

SECTIONS
{
  . = 0x80000000;
  .text.init : { *(.text.init) }
  .text : { *(.text) }
  .data : ALIGN(4096) { *(.data .data.* .bss .bss.*) }
  _end = .;
  /* Where a test says how it went, at a place that `official` knows. */
  . = 0x80040000;
  .tohost : { *(.tohost) }
}
