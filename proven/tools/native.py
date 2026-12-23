"""Runs translated blocks on this computer's processor, and compares with the rulebook.

usage: native.py RATTLE_FOLDER TRANSLATOR_LIBRARY [TESTS] [SEED]

AnTT computes, for each random block and state, both the machine code and what the rulebook's
`follow` leaves. A small C program then runs that code. The proof is about Rattle's definition of
x86, so this checks what no proof can: that the processor and the assembler agree with it.
"""

import random
import re
import subprocess
import sys
from pathlib import Path

RAM = 192  # bytes, of which the block's code is somewhere in the middle
START = 0x80000000

HARNESS = r"""
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <sys/mman.h>
typedef uint64_t block(uint32_t *registers, uint8_t *ram, uint64_t length);
struct test { const uint8_t *code; int size; uint32_t before[32], after[32]; uint8_t ram[RAM], left[RAM]; uint64_t answer; };
TESTS
int main(void) {
  int wrong = 0, n = sizeof tests / sizeof *tests;
  uint8_t *page = mmap(0, 1 << 16, PROT_READ | PROT_WRITE | PROT_EXEC, MAP_PRIVATE | MAP_ANONYMOUS, -1, 0);
  for (int i = 0; i < n; i++) {
    struct test *t = &tests[i];
    uint32_t registers[34]; uint8_t ram[RAM + 16];
    memset(registers, 0xa5, sizeof registers); memset(ram, 0xa5, sizeof ram);
    memcpy(registers + 1, t->before, 128); memcpy(ram + 8, t->ram, RAM);
    memcpy(page, t->code, t->size);
    uint64_t answer = ((block *)page)(registers + 1, ram + 8, RAM);
    int bad = answer != t->answer || memcmp(registers + 1, t->after, 128) || memcmp(ram + 8, t->left, RAM)
      || registers[0] != 0xa5a5a5a5 || registers[33] != 0xa5a5a5a5;
    for (int k = 0; k < 8; k++) bad |= ram[k] != 0xa5 || ram[RAM + 8 + k] != 0xa5;
    if (bad) { wrong++; printf("test %d differs: %llx, not %llx\n", i, (long long)answer, (long long)t->answer); }
  }
  printf("%d blocks ran, %d differ from the rulebook\n", n, wrong);
  return wrong != 0;
}
"""


def word(rng):
    """A random instruction, often one that a block can run."""
    rd, rs1, rs2 = (rng.choice([0, 5, 6, 7, 8, 9, 10, 31]) for _ in range(3))
    base = rng.choice([1, 2, 3])  # These registers point into RAM, or near its ends.
    near = rng.randrange(-24, 24) & 0xFFF
    kind = rng.randrange(20)
    if kind < 6:
        funct7, funct3 = rng.choice([(0, k) for k in range(8)] + [(32, 0), (32, 5)] + [(1, k) for k in range(5)] * 2)
        return funct7 << 25 | rs2 << 20 | rs1 << 15 | funct3 << 12 | rd << 7 | 0x33
    if kind < 9:
        funct3 = rng.randrange(8)
        value = rng.getrandbits(12)
        if funct3 in (1, 5):
            value = value & 31 | (rng.choice([0, 0x400]) if funct3 == 5 else 0)
        return value << 20 | rs1 << 15 | funct3 << 12 | rd << 7 | 0x13
    if kind < 12:
        return near << 20 | base << 15 | rng.choice([0, 1, 2, 4, 5]) << 12 | rd << 7 | 0x03
    if kind < 15:
        return near >> 5 << 25 | rs2 << 20 | base << 15 | rng.randrange(3) << 12 | (near & 31) << 7 | 0x23
    if kind == 15:
        return rng.getrandbits(20) << 12 | rd << 7 | rng.choice([0x37, 0x17])
    if kind == 16:
        return rng.getrandbits(7) << 25 | rs2 << 20 | rs1 << 15 | rng.choice([0, 1, 4, 5, 6, 7]) << 12 | rng.getrandbits(5) << 7 | 0x63
    if kind == 17:
        return rng.getrandbits(20) << 12 | rd << 7 | 0x6F
    if kind == 18:
        return rng.getrandbits(12) << 20 | rng.choice([base, rs1]) << 15 | rd << 7 | 0x67
    return rng.choice([0x0F, 0x73, 0x100073, rng.getrandbits(32)])


def main():
    rattle, library = Path(sys.argv[1]), Path(sys.argv[2])
    count = int(sys.argv[3]) if len(sys.argv) > 3 else 200
    rng = random.Random(int(sys.argv[4]) if len(sys.argv) > 4 else 1)
    edges = [0, 1, 2, 31, 32, 0x7FFFFFFF, 0x80000000, 0x80000001, 0xFFFFFFFF, 0xFFFFFFFE, 0xFFFF, 0x10000]
    states, lines = [], []
    for i in range(count):
        words = [word(rng) for _ in range(rng.randrange(1, 6))]
        start = START + 4 * rng.randrange(0, (RAM - 4 * len(words)) // 4)
        registers = [rng.choice(edges) if rng.random() < 0.5 else rng.getrandbits(32) for _ in range(32)]
        registers[0] = 0
        for r in (1, 2, 3):
            registers[r] = rng.choice([START, START + RAM, start, START + rng.randrange(RAM)])
        ram = [rng.getrandbits(8) for _ in range(RAM)]
        states.append((registers, ram))
        lines.append(f"\ncode{i} : Option (List ℕ)\ncode{i} = assemble false (translated {start} [ {', '.join(map(str, words))} ])\n"
                     f"\nleft{i} : Machine × ℕ\nleft{i} = follow {start} {len(words)} [ {', '.join(map(str, words))} ] 0 (record {{ pc = {start}; "
                     f"registers = [ {', '.join(map(str, registers))} ]; ram = [ {', '.join(map(str, ram))} ] }})\n")
    names = ", ".join(f"(code{i}, left{i})" for i in range(count))
    test = library / "src" / "Native.antt"
    test.write_text("from Prim.Native.Nat use ℕ\nfrom RattleAssembly.Encoding use assemble\nfrom BookSpecs.Rulebook use Machine\n"
                    "from TranslatorSpecs.Translate use follow, translated\nfrom std.Bool use false\nfrom std.List use List, [], ◌∷◌\n"
                    "from std.Option use Option\n" + "".join(f"{it}\n" for it in lines)
                    + f"\nall : List (Option (List ℕ) × (Machine × ℕ))\nall = [ {names} ]\n")
    # A file is a module only if the library names it.
    top = library / "src" / "Lib.antt"
    if "mod Native" not in top.read_text():
        top.write_text(top.read_text().replace("pub mod Translate\n", "pub mod Translate\npub mod Native\n", 1))
    out = subprocess.run([rattle / "build/cargo/release/antt", "nf", "--whole", test, "all"], capture_output=True, text=True)
    if out.returncode:
        sys.exit(out.stdout[-3000:] + out.stderr[-3000:])
    if "--show" in sys.argv:
        print(out.stdout[:3000])
    answers = re.findall(r"\(\s*(?:std\.Option\.)?(some|none)\b(.*?)(?=\(\s*(?:std\.Option\.)?(?:some|none)\b|\Z)", out.stdout, flags=re.S)
    assert len(answers) == count, (len(answers), out.stdout[:1500])
    codes, tests, ran, whole = [], [], 0, 0
    for i, (kind, text) in enumerate(answers):
        assert kind == "some", f"block {i} can't be encoded"
        code, rest = text.split("pc", 1)
        code = re.findall(r"\d+", code)
        numbers = [int(it) for it in re.findall(r"\d+", rest)]
        pc, after, left, done = numbers[0], numbers[1:33], numbers[33:33 + RAM], numbers[33 + RAM]
        ran += done
        registers, ram = states[i]
        row = lambda it: "{" + ",".join(f"{v}u" for v in it) + "}"
        codes.append(f"static const uint8_t code{i}[] = {{{','.join(code)}}};")
        tests.append(f"{{code{i}, {len(code)}, {row(registers)}, {row(after)}, {row(ram)}, {row(left)}, {pc + (done << 32)}ull}}")
    program = library / "native.c"
    program.write_text(HARNESS.replace("TESTS", "\n".join(codes) + "\nstruct test tests[] = {" + ",\n".join(tests) + "};").replace("RAM]", f"{RAM}]").replace("RAM", str(RAM)))
    subprocess.run(["gcc", "-O1", "-o", library / "native", program], check=True)
    print(f"{ran} instructions in {count} blocks", flush=True)
    sys.exit(subprocess.run([library / "native"]).returncode)


main()
