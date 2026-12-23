"""The same as break.py, for the crates `computer` and `history`.

usage: break_computer.py RATTLE WORK_FOLDER
"""
import shutil
import subprocess
import sys
from pathlib import Path

RATTLE, WORK = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve()
HERE = Path(__file__).resolve().parent.parent
TESTS = HERE.parent / "build/guest/official"
CONTROL, RUN, DEVICES = "computer/src/control.rt", "computer/src/run.rt", "computer/src/devices.rt"
TAPE, SNAPSHOT = "history/src/tape.rt", "history/src/snapshot.rt"
MISTAKES = [
    ("none, to see that both accept it", RUN, "", ""),
    ("the upper half of the deadline is lost", DEVICES, "self.deadline = self.deadline / 0x1_0000_0000 * 0x1_0000_0000 + u64::from(value);", "self.deadline = u64::from(value);"),
    ("the timer goes off one tick late", RUN, "self.control.timer_enabled && self.devices.deadline <= self.devices.clock", "self.control.timer_enabled && self.devices.deadline < self.devices.clock"),
    ("the timer interrupts a trap handler", RUN, "if due && (self.control.interruptible || !self.control.privileged) {", "if due {"),
    ("sleep lasts past the deadline", RUN, "let until = self.devices.deadline - self.devices.clock;", "let until = (self.devices.deadline - self.devices.clock).saturating_add(1);"),
    ("a system call in the fast loop returns past itself", RUN, "                machine.pc = pc;\n                return ran;", "                return ran;"),
    ("the fast loop counts one instruction too many", RUN, "Outcome::Fault(_) => return ran,", "Outcome::Fault(_) => return ran + 1,"),
    ("a typed byte is read twice", DEVICES, "u32::from(self.typed.remove(0))", "self.typed.first().map_or(0, |it| u32::from(*it))"),
    ("read-only control registers can be written", RUN, "writes && number >= 0xc00", "false"),
    ("a snapshot restores the first control registers", SNAPSHOT, "        control: it.control,\n", "        control: start.control,\n"),
    ("going back takes a snapshot that is too late", TAPE, "if at <= count && at >= from {", "if at >= from {"),
    ("snapshots of a forgotten future are kept", TAPE, "if self.snapshots[index].machine.count > self.position {", "if self.snapshots[index].machine.count > self.position + 1 {"),
    ("what was typed is replayed one slice late", TAPE, "play_slice(&mut self.state, self.keys[self.position]);\n            self.position += 1;", "self.position += 1;\n            if self.position < self.keys.len() {\n                play_slice(&mut self.state, self.keys[self.position]);\n            }"),
]
USES = {"rulebook": "", "machine": ",rulebook", "translator": ",rulebook,machine", "blocks": ",rulebook,machine,translator",
        "runner": ",rulebook,machine,blocks", "computer": ",rulebook,machine"}
CORE = ["core", "os", "access", "heap", "global", "alloc", "std"]


def tests_pass():
    parts = [f"{it}={RATTLE}/bazel-bin/library/{it}/{it}.rti" for it in CORE]
    parts += [f"{it}={it}/src/lib.rt,core,std{more}" for it, more in USES.items()]
    subprocess.run([RATTLE / "build/rattle", "build", "--unproved", "--crate-name", "official", "--output", "official.out",
                    "--library-crates", ",".join(CORE), *parts, "official=official/src/main.rt,core,std,runner,computer"],
                   cwd=WORK, check=True, capture_output=True)
    return subprocess.run([WORK / "official.out", TESTS], capture_output=True, timeout=300).returncode == 0


def proof_passes():
    ran = subprocess.run(["bazel", "build", "//history"], cwd=WORK, capture_output=True, text=True, stdin=subprocess.DEVNULL)
    refused = [it.split()[1] for it in ran.stderr.splitlines() if it.strip().startswith(("--> computer/", "--> history/"))]
    if ran.returncode and not refused:
        sys.exit(f"the build failed for another reason:\n{ran.stderr[-2000:]}")
    return ran.returncode == 0, refused


shutil.copytree(HERE, WORK, dirs_exist_ok=True)
surprise = False
for name, file, right, wrong in MISTAKES:
    source = (HERE / file).read_text(newline="")
    if right and source.count(right) != 1:
        sys.exit(f"{name}: the code to change is there {source.count(right)} times")
    (WORK / file).write_text(source.replace(right, wrong) if right else source, newline="")
    tests = "accept" if tests_pass() else "reject"
    proved, refused = proof_passes()
    print(f"tests {tests}, proof {'accepts' if proved else 'rejects'}: {name}" + ("" if proved else f"  ({refused[0]})"), flush=True)
    surprise |= proved != (not right)
    (WORK / file).write_text(source, newline="")
sys.exit(surprise)
