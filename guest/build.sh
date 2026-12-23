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
echo "built $count official tests"
