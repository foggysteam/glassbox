# Glassbox

**A RISC-V computer, proven correct, that boots Linux and can go back to any moment.**

![Linux runs in a browser, its programs are deleted with rm -rf, the time bar is dragged back, and everything is there again](docs/linux.gif)

Glassbox is an emulator written in [Rattle](https://github.com/anthropics/rattle), a language whose compiler
checks proofs about the program. It is proven to do exactly what
[a rulebook of RISC-V](proven/rulebook/specs/Rulebook.antt) says, for every instruction in every state. On it run
Linux 6.18.7, with a shell in the browser, and Doom.

## The proof

An instruction, from [`machine/src/lib.rt`](proven/machine/src/lib.rt). The emulator decodes and computes in its own,
fast way, and the contract says that the result is always the rulebook's:

```rust
pub fn step(state: &mut State) -> Outcome
    ensures { (state.new, result) ≡ book.step state.old }
```

A whole computer, from [`computer/src/run.rt`](proven/computer/src/run.rt), with its traps, timer, serial port, atomic
instructions and sleep. It takes shortcuts to be fast, and this says that they change nothing:

```rust
pub fn run(&mut self, count: u64)
    ensures { self.new ≡ specs.ticks count self.old }
```

Going back in time, from [`history/src/tape.rt`](proven/history/src/tape.rt). Any earlier moment is exactly the computer
that was there, down to the last byte of RAM:

```rust
pub fn go_to(&mut self, count: usize)
    ensures arrives { count ≤ length self.old.keys →
        self.new.state ≡ specs.play specs.slice self.old.start (take count self.old.keys) }
```

There are no axioms of our own, no `unsafe` and no skipped proofs.

## Doom

![Doom is played, the time bar is dragged back, and the game goes on differently from there](docs/doom.gif)

For Doom, a [translator](proven/translator/specs/Translate.antt) turns RISC-V into x86 machine code, and is proven for
every block of code that it could be given. That makes Doom three times as fast. Linux runs without it: its code jumps
so often that looking for the next block costs more than it saves.

## Who notices a bug?

| | Official RISC-V tests | Proof |
|---|---|---|
| 10 bugs planted in the processor | found 9 | **found 10** |
| 12 bugs planted in the computer and in going back | found 2 | **found 12** |

The official tests never go back in time, so they had no chance with 4 of the last 12. To repeat it, run
[`break.py`](proven/tools/break.py) and [`break_computer.py`](proven/tools/break_computer.py).

| Test of the finished programs | Result |
|---|---|
| Official RISC-V tests, 153 runs on the processor and 76 on the whole computer | all pass |
| [397 random moments](proven/tools/time_travel_test.py) in 140 seconds of Linux | all exactly as before |
| [6,650 random blocks](proven/tools/native.py) of translated code on a real x86 processor | all as the rulebook says |

Linux starts in about 0.4 seconds and runs at about 147 million instructions per second on the PC
that it was made on.

## What to trust, and what is missing

- **The rulebooks have to be right.** They were written from the RISC-V manuals. The official tests check them, and so
  does Linux. Rattle itself has to be right too, and it is a research preview.
- **The web pages, and the programs' input and output, are tested, not proven.**
- **It is a small computer:** 32-bit (RV32IMA), one core, 32 MB of RAM, no virtual memory, no memory protection, no
  network and no disk. It runs Linux as built for small chips, not Debian or Ubuntu. One official test, `pmpaddr`, is
  left out, as it is about memory protection.

## Run it

Nothing has to be compiled. The download has Linux, Doom and the two programs that run them:
[glassbox.tar.gz](https://github.com/foggysteam/glassbox/releases/latest/download/glassbox.tar.gz), 14 MB. It needs an x86-64
processor from about 2013 or later, or a Mac.

Afterwards, Linux is at http://localhost:8070 and Doom at http://localhost:8060. Ctrl+C in the terminal stops them.

### Linux

```sh
curl -LO https://github.com/foggysteam/glassbox/releases/latest/download/glassbox.tar.gz
tar -xf glassbox.tar.gz && cd glassbox
./terminal linux linux.dtb        # Linux
./arcade doom freedoom1.wad       # Doom
```

### Windows 10 and 11

It runs in WSL. If you don't have that, run `wsl --install` once and restart. Then, in PowerShell:

```powershell
curl.exe -LO https://github.com/foggysteam/glassbox/releases/latest/download/glassbox.tar.gz
tar -xf glassbox.tar.gz; cd glassbox
wsl ./terminal linux linux.dtb        # Linux
wsl ./arcade doom freedoom1.wad       # Doom
```

### macOS

Rattle makes programs for x86-64 Linux only, so on a Mac they run in [Docker Desktop](https://www.docker.com/products/docker-desktop/).
This hasn't been tried on a real Mac yet, only the same commands on a PC. On Apple silicon, expect it to be slower.

```sh
curl -LO https://github.com/foggysteam/glassbox/releases/latest/download/glassbox.tar.gz
tar -xf glassbox.tar.gz && cd glassbox

# Linux
docker run --rm -it --init --platform linux/amd64 -v "$PWD:/glassbox" -w /glassbox \
  -p 127.0.0.1:8070:8070 alpine ./terminal linux linux.dtb 0.0.0.0:8070

# Doom
docker run --rm -it --init --platform linux/amd64 -v "$PWD:/glassbox" -w /glassbox \
  -p 127.0.0.1:8060:8060 alpine ./arcade doom freedoom1.wad 0.0.0.0:8060
```

## Check the proofs yourself

This needs x86-64 Linux or WSL, `gcc-riscv64-unknown-elf`, and
[Rattle built from source](https://github.com/anthropics/rattle/blob/main/rattle/README.md#building-from-source) in a folder next to
this one. Building Rattle takes hours and about 32 GB of memory. For another place, put
`common --override_module=rattle=/path/to/rattle/rattle` in `proven/user.bazelrc`.

```sh
cd proven
bazel build //...       # checks every proof
```

To also build what runs inside the emulator, from the top folder:

```sh
guest/build.sh          # the test programs
guest/doom/build.sh     # Doom, downloads 24 MB
guest/linux/build.sh    # Linux and its compiler, takes about an hour and 10 GB
```

## Where things are

| In `proven/` | |
|---|---|
| `rulebook` | What RISC-V is, in logic, and the same as a program that can be tested |
| `machine` | The emulator of the processor |
| `computer` | The computer around it, with [its own rulebook](proven/computer/specs/Rules.antt) |
| `history`, `rewind` | Going back in time, for Linux and for games |
| `translator`, `blocks` | RISC-V to x86 machine code, and the blocks made for Doom |
| `terminal`, `arcade` | Linux and games in the browser |
| `linux`, `glassbox`, `runner` | The same on the command line, and what games ask of their host |
| `official`, `lockstep`, `tools` | Tests |

## License

[Apache 2.0](LICENSE), except for the machine code made from Doom in `proven/blocks`, which is under the GPL like Doom
itself. [NOTICE](NOTICE) has the details.

Thanks to [Linux](https://kernel.org), [Buildroot](https://buildroot.org), [BusyBox](https://busybox.net),
[doomgeneric](https://github.com/ozkl/doomgeneric), [Freedoom](https://freedoom.github.io) and
[riscv-tests](https://github.com/riscv-software-src/riscv-tests). The scripts in `guest/` download them, and each release has
the sources of those that are in its download.
