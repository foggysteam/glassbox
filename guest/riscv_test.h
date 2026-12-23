// What the official tests expect from their surroundings, for a machine with no privileged mode.
// The usual version sets up traps and page tables, which RV32IM does not have. The tests
// themselves are used unchanged: they exit with 0, or with the number of the case that failed.

#ifndef GLASSBOX_RISCV_TEST_H
#define GLASSBOX_RISCV_TEST_H

#define TESTNUM gp

#define RVTEST_RV32U
#define RVTEST_RV64U

#define RVTEST_CODE_BEGIN \
  .section .text.start; \
  .globl _start; \
_start: \
  li TESTNUM, 0;

#define RVTEST_CODE_END

#define RVTEST_PASS \
  li a0, 0; \
  li a7, 93; \
  ecall;

// Case 0 would look like a pass, so it becomes 255.
#define RVTEST_FAIL \
  mv a0, TESTNUM; \
  bnez a0, 1f; \
  li a0, 255; \
1: \
  li a7, 93; \
  ecall;

#define RVTEST_DATA_BEGIN .balign 16;
#define RVTEST_DATA_END

#endif
