# Glassbox

A RISC-V (RV32IM) emulator written in [Rattle](https://github.com/anthropics/rattle) and proven to follow
[its rulebook](proven/rulebook/specs/Rulebook.antt) on every instruction. It plays Doom in the browser, with exact rewind.

## Build

Needs Linux or WSL, `gcc-riscv64-unknown-elf`, and Rattle built in a folder next to this one. For another
place, put `common --override_module=rattle=/path/to/rattle/rattle` in `proven/user.bazelrc`.

```sh
guest/build.sh          # the guest programs
guest/doom/build.sh     # Doom, downloads 24 MB
cd proven
bazel build //rulebook //machine //translator //blocks //runner //rewind //glassbox //arcade  # checks the proofs
```

## Play

```sh
bazel run //arcade -- "$PWD/../build/guest/doom" "$PWD/../build/guest/freedoom1.wad"
```

Then open http://localhost:8060.
