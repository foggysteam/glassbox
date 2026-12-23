#!/bin/bash
# Builds the programs that run inside the machine: the demos and the official RISC-V tests.
# Needs git and gcc-riscv64-unknown-elf. The results go to build/guest.

set -euo pipefail
cd "$(dirname "$0")/.."

commit=d11abcf43810c3f3abcb3e033d4b7de165cd07e7
tests=build/riscv-tests
out=build/guest

if [ ! -d $tests ]; then
  git init -q $tests
  git -C $tests fetch -q --depth 1 https://github.com/riscv-software-src/riscv-tests $commit
  git -C $tests checkout -q FETCH_HEAD
fi
[ "$(git -C $tests rev-parse HEAD)" = $commit ] || { echo "$tests is not at $commit" >&2; exit 1; }

env=$tests/env
if [ ! -e $env/p/riscv_test.h ]; then
  git -C $tests submodule update -q --init --depth 1 env
fi

compile() {
  riscv64-unknown-elf-gcc -march=rv32im_zifencei -mabi=ilp32 -mcmodel=medany -static \
    -nostdlib -nostartfiles -T guest/link.ld -Wl,--no-warn-rwx-segments "$@"
}

mkdir -p $out/official
for demo in mandelbrot breakout; do
  compile -O2 -Wall -ffreestanding -fno-tree-loop-distribute-patterns \
    guest/start.S guest/$demo.c -o $out/$demo
done

count=0
for suite in rv32ui rv32um; do
  mkdir -p $out/official/$suite
  for source in $tests/isa/$suite/*.S; do
    compile -Iguest -I$tests/isa/macros/scalar "$source" -o "$out/official/$suite/$(basename "$source" .S)"
    count=$((count + 1))
  done
done

# The same tests and some more, with their own startup code, for the whole computer
for suite in rv32ui rv32um rv32ua rv32mi; do
  mkdir -p $out/official/computer/$suite
  for source in $tests/isa/$suite/*.S; do
    name=$(basename "$source" .S)
    riscv64-unknown-elf-gcc -march=rv32ima_zicsr_zifencei -mabi=ilp32 -mcmodel=medany -static \
      -nostdlib -nostartfiles -T guest/official.ld -Wl,--no-warn-rwx-segments \
      -I$env/p -I$env -I$tests/isa/macros/scalar "$source" -o $out/official/computer/$suite/$name.elf
    riscv64-unknown-elf-objcopy -O binary $out/official/computer/$suite/$name.elf \
      $out/official/computer/$suite/$name
    rm $out/official/computer/$suite/$name.elf
    count=$((count + 1))
  done
done
echo "built $count official tests"
