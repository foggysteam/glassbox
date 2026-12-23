"""Writes the crate `blocks`: proven machine code for the parts of guest programs where time goes.

usage: blocks.py CRATE_FOLDER PROGRAM[:FUNCTION,..][@PROFILE]...

PROGRAM is an ELF file. Its functions are cut into blocks, all of them if none is named. A PROFILE has
lines of an address and a count, as `glassbox --profile` writes them, and picks the blocks that
ran the most. This tool decides only which words get machine code, so nothing rests on it: the code
is computed in AnTT, and each block checks that RAM holds its words before it runs.
"""

import struct
import sys
from pathlib import Path

START = 0x80000000
LONGEST = 48
MOST = 400  # blocks from one profile
SHORTEST = 3


def read(path):
    """The words of the ELF's code, and its functions."""
    file = Path(path).read_bytes()
    at, size, count = struct.unpack_from("<I", file, 32)[0], *struct.unpack_from("<HH", file, 46)
    sections = [struct.unpack_from("<10I", file, at + size * i) for i in range(count)]
    code, functions = {}, {}
    for kind, flags, address, offset, length, link in ((s[1], s[2], s[3], s[4], s[5], s[6]) for s in sections):
        if kind == 1 and flags & 4:
            for i in range(0, length - 3, 4):
                code[address + i] = struct.unpack_from("<I", file, offset + i)[0]
        if kind == 2:
            names = sections[link][4]
            for i in range(offset, offset + length, 16):
                name, value, extent, info = struct.unpack_from("<IIIB", file, i)
                if info & 15 == 2 and extent:
                    text = file[names + name : file.index(b"\0", names + name)].decode()
                    functions[text] = (value, extent)
    return code, functions


def signed(value, bits):
    return value - (1 << bits) if value >> (bits - 1) else value


def field(word, low, count):
    return word >> low & (1 << count) - 1


def target(address, word):
    """Where a branch or a `jal` goes"""
    if word & 0x7F == 0x63:
        return address + signed(field(word, 31, 1) << 12 | field(word, 7, 1) << 11 | field(word, 25, 6) << 5 | field(word, 8, 4) << 1, 13)
    if word & 0x7F == 0x6F:
        return address + signed(field(word, 31, 1) << 20 | field(word, 12, 8) << 12 | field(word, 20, 1) << 11 | field(word, 21, 10) << 1, 21)
    return None


def ends(word):
    return word & 0x7F in (0x63, 0x6F, 0x67)


def refused(word):
    """What a block leaves to the emulator: division and system calls"""
    return word & 0x7F == 0x73 or word & 0xFE00407F == 0x02004033


def block(code, start):
    words = []
    while len(words) < LONGEST and start + 4 * len(words) in code:
        word = code[start + 4 * len(words)]
        if refused(word):
            break
        words.append(word)
        if ends(word):
            break
    return words


def starts(code, first, extent):
    """Where control can arrive in a function"""
    found = {first}
    for address in range(first, first + extent, 4):
        word = code[address]
        if ends(word) or refused(word):
            found.add(address + 4)
        to = target(address, word)
        if to is not None and first <= to < first + extent:
            found.add(to)
    return found


def main():
    folder = Path(sys.argv[1])
    blocks = {}
    for argument in sys.argv[2:]:
        rest, _, profile = argument.partition("@")
        path, _, names = rest.partition(":")
        code, functions = read(path)
        wanted = set()
        for name in names.split(",") if names else functions:
            wanted |= starts(code, *functions[name])
        if profile:
            counts = {int(a, 16): int(n) for a, n in map(str.split, Path(profile).read_text().splitlines())}
            work = lambda start: sum(counts.get(start + 4 * i, 0) for i in range(len(block(code, start))))
            ranked = sorted(wanted, key=work, reverse=True)[:MOST]
            wanted = {start for start in ranked if work(start)}
            covered = {start + 4 * i for start in wanted for i in range(len(block(code, start)))}
            share = sum(counts.get(it, 0) for it in covered) / sum(counts.values())
            print(f"{Path(path).name}: {len(wanted)} blocks cover {share:.1%} of what ran")
        for start in sorted(wanted):
            words = block(code, start)
            if len(words) >= SHORTEST:
                blocks.setdefault((start, tuple(words)), Path(path).name)

    by_start = {}
    for (start, words), program in blocks.items():
        by_start.setdefault(start, []).append((words, program))
    name = lambda start, k: f"{start:08x}" + ("" if k == 0 else f"_{k}")

    code, arms, specs, proofs = [], [], [], []
    for start, choices in sorted(by_start.items()):
        arm = []
        for k, (words, program) in enumerate(choices):
            it = name(start, k)
            row = ", ".join(f"0x{word:08x}" for word in words)
            code.append(f"""
// {program}
const WORDS_{it.upper()}: [u32; {len(words)}] = [{row}];

asm fn block_{it}(registers: &mut [u32; 32], ram: &mut [u8]) -> u64
    requires addressable {{ length ram.old ≤ 2 ^ 31 }}
    requires zero_register {{ get_or registers.old 0 0 ≡ 0 }}
    ensures {{ block.Did {start} specs.words_{it} registers.old ram.old result registers.new ram.new }}
    for "x86-64-v3" {{ specs.code_{it} }}
{{
    translator::follow(&WORDS_{it.upper()}, 0x{start:08x}, registers, ram)
}}

fn run_{it}(state: &mut State) -> u64
    requires {{ state.old.pc ≡ {start} }}
    ensures runs {{ block.steps result state.old ≡ Some state.new }}
    ensures short {{ result ≤ {LONGEST} }}
{{
    if !translator::holds_code(&WORDS_{it.upper()}, {start - START}, &state.ram) {{
        return 0;
    }}
    let answer = block_{it}(&mut state.registers, &mut state.ram);
    state.pc = (answer % 0x1_0000_0000) as u32;
    answer / 0x1_0000_0000
}}
""")
            arm.append(f"run_{it}(state)")
            proofs.append(f"""
pub block_{it}-asm-by_hand {{𝓁}} : assembly.block_{it} {{𝓁}}
block_{it}-asm-by_hand _ registers ram valid requires =
    block_is_right {start} specs.words_{it} registers.old ram.old omega valid.0 valid.1.0 requires.addressable

pub run_{it}-invariant_of-state {{𝓁}} : needs.run_{it}-invariant_of-state-goal {{𝓁}}
run_{it}-invariant_of-state known =
    let ran = block_ran {start} specs.words_{it} omega known.fields_of-state.registers known.deref_mut.result.old
        known.ranges-fields_of-state.state-registers-length
        known.ranges-fields_of-state.state-registers-items
        (grind) known.deref_mut.range-items (grind) _ _ _ known.block_{it}-answer.ensures.value in
    grind (ran)

pub run_{it}-returns-clause-runs {{𝓁}} : needs.run_{it}-returns-clause-runs-goal {{𝓁}}
run_{it}-returns-clause-runs known =
    let ran = block_ran {start} specs.words_{it} omega known.fields_of-state.registers known.deref_mut.result.old
        known.ranges-fields_of-state.state-registers-length
        known.ranges-fields_of-state.state-registers-items
        (grind) known.deref_mut.range-items (grind) _ _ _ known.block_{it}-answer.ensures.value in
    grind (ran)

pub run_{it}-returns-clause-short {{𝓁}} : needs.run_{it}-returns-clause-short-goal {{𝓁}}
run_{it}-returns-clause-short known =
    let ran = block_ran {start} specs.words_{it} omega known.fields_of-state.registers known.deref_mut.result.old
        known.ranges-fields_of-state.state-registers-length
        known.ranges-fields_of-state.state-registers-items
        (grind) known.deref_mut.range-items (grind) _ _ _ known.block_{it}-answer.ensures.value in
    grind (ran)
""")
            specs.append(f"\nabbrev pub words_{it} : List ℕ\nwords_{it} = [ {', '.join(map(str, words))} ]\n"
                         f"\nabbrev pub code_{it} : Body\ncode_{it} = body {start} words_{it}\n")
        body = arm[0]
        for other in arm[1:]:
            body = f"{{ let ran = {body}; if ran > 0 {{ ran }} else {{ {other} }} }}"
        arms.append(f"        0x{start:08x} => {body},\n")

    (folder / "src").mkdir(parents=True, exist_ok=True)
    (folder / "specs").mkdir(exist_ok=True)
    (folder / "src" / "lib.rt").write_text(f"""//! Machine code for the parts of some guest programs where time goes. `tools/blocks.py` wrote this
//! file, and only picked the words: their code is computed in AnTT, by a translator that is proven.

#![targets("x86_64-linux")]
#![total]

use rulebook::State;

/// No block has more instructions than this.
pub const LONGEST: u64 = {LONGEST};

ghost {{ use Rattle.translator.specs as block }};
ghost {{ from native.List use get_or }};

/// Runs the block that starts where the machine is, if there is one, and says how many
/// instructions that was.
pub fn leap(state: &mut State) -> u64
    ensures runs {{ block.steps result state.old ≡ Some state.new }}
    ensures short {{ result ≤ {LONGEST} }}
{{
    match state.pc {{
{''.join(arms)}        _ => 0,
    }}
}}
{''.join(code)}""", newline="")
    (folder / "specs" / "Lib.antt").write_text("""-- The words of each block, and their machine code. `tools/blocks.py` wrote this file.

from Prim.Native.Nat use ℕ
from RattleAssembly.Body use Body
from Rattle.translator.specs.Translate use body
from std.List use List, [], ◌∷◌
""" + "".join(specs), newline="")
    (folder / "proofs").mkdir(exist_ok=True)
    (folder / "proofs" / "Blocks.antt").write_text("""-- The machine code of each block is right. `tools/blocks.py` wrote this file, and every proof in it is
-- the same theorem: `block_is_right` holds for all blocks.

from RattleGenerated.Prelude use ThisTarget
mod Blocks ⦃this_target : ThisTarget⦄ where

use Rattle.blocks.crate.assembly as assembly
use Rattle.blocks.crate.needs as needs
use Rattle.blocks.specs as specs
from Rattle.translator.specs.Lemmas.Correct use block_is_right
from Rattle.translator.specs.Lemmas.Kept use block_ran
""" + "".join(proofs), newline="")
    total = sum(len(words) for _, words in blocks)
    print(f"{len(blocks)} blocks with {total} instructions")


main()
