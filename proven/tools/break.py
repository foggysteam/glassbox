"""Plants one mistake at a time in the emulator, and asks who notices: the official RISC-V tests, and
the proof. Each mistake goes in a copy, so the project itself is left alone.

usage: break.py RATTLE WORK_FOLDER, where RATTLE is the `rattle` folder of a built checkout
"""
import shutil
import subprocess
import sys
from pathlib import Path

RATTLE, WORK = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve()
HERE = Path(__file__).resolve().parent.parent
TESTS = HERE.parent / "build/guest/official"

MISTAKES = [
    ("none, to see that both accept it", "", ""),
    ("`blt` compares without signs", "4 => a.cast_signed() < b.cast_signed(),", "4 => a < b,"),
    ("`sra` shifts in zeros", "if other { (a.cast_signed() >> amount).cast_unsigned() } else { a >> amount }", "a >> amount"),
    ("`lb` forgets the sign", "0 => i32::from(ram[at].cast_signed()).cast_unsigned(),", "0 => u32::from(ram[at]),"),
    ("`mulhsu` takes both as signed", "i64::from(sa) * i64::from(b)", "i64::from(sa) * i64::from(sb)"),
    ("`rem` by zero gives zero", "6 => if b == 0 { a }", "6 => if b == 0 { 0 }"),
    ("a load to register 0 lands", "    if rd != 0 {\n        registers[rd] = value;\n    }", "    registers[rd] = value;"),
    ("`jalr` keeps the lowest bit", "a.wrapping_add(immediate(word)) & !1", "a.wrapping_add(immediate(word))"),
    ("the last bytes of RAM are out of reach", "at < ram && count <= ram - at", "at < ram && count < ram - at"),
    ("shift with an unknown funct7 is accepted", "funct3 == 1 && funct7 != 0 || ", ""),
    ("a jump to an odd address writes the link first", """    if target & 3 != 0 {
        return (pc, Outcome::Fault(Fault::Jump { target }));
    }
    if rd != 0 {
        registers[rd] = pc.wrapping_add(4);
    }
""", """    if rd != 0 {
        registers[rd] = pc.wrapping_add(4);
    }
    if target & 3 != 0 {
        return (pc, Outcome::Fault(Fault::Jump { target }));
    }
"""),
]
USES = {"rulebook": "", "machine": ",rulebook", "translator": ",rulebook,machine", "blocks": ",rulebook,machine,translator",
        "runner": ",rulebook,machine,blocks", "computer": ",rulebook,machine"}
CORE = ["core", "os", "access", "heap", "global", "alloc", "std"]


def tests_pass(folder):
    parts = [f"{it}={RATTLE}/bazel-bin/library/{it}/{it}.rti" for it in CORE]
    parts += [f"{it}={it}/src/lib.rt,core,std{more}" for it, more in USES.items()]
    subprocess.run([RATTLE / "build/rattle", "build", "--unproved", "--crate-name", "official", "--output", "official.out",
                    "--library-crates", ",".join(CORE), *parts, "official=official/src/main.rt,core,std,runner,computer"],
                   cwd=folder, check=True, capture_output=True)
    ran = subprocess.run([folder / "official.out", TESTS], capture_output=True, text=True, timeout=300)
    return ran.returncode == 0


def proof_passes(folder):
    ran = subprocess.run(["bazel", "build", "//machine"], cwd=folder, capture_output=True, text=True, stdin=subprocess.DEVNULL)
    # A refusal points at the code or at its proof. Anything else, such as a missing tool, is no verdict.
    refused = [it.split()[1] for it in ran.stderr.splitlines() if it.strip().startswith("--> machine/")]
    if "Checking the" not in ran.stderr:
        refused = []
    if ran.returncode and not refused:
        sys.exit(f"the build failed for another reason:\n{ran.stderr[-2000:]}")
    return ran.returncode == 0, refused


source = (HERE / "machine/src/lib.rt").read_text(newline="")
shutil.copytree(HERE, WORK, dirs_exist_ok=True)
surprise = False
for name, right, wrong in MISTAKES:
    if right and source.count(right) != 1:
        sys.exit(f"{name}: the code to change is there {source.count(right)} times")
    (WORK / "machine/src/lib.rt").write_text(source.replace(right, wrong) if right else source, newline="")
    tests = "accept" if tests_pass(WORK) else "reject"
    proved, refused = proof_passes(WORK)
    where = "" if proved else f"  ({refused[0]})"
    print(f"tests {tests}, proof {'accepts' if proved else 'rejects'}: {name}{where}", flush=True)
    surprise |= proved != (not right)
sys.exit(surprise)
