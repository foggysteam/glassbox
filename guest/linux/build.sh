#!/bin/bash
# Builds Linux and BusyBox for the computer, from their official sources, with a compiler that
# Buildroot builds first. It takes about an hour, and 10 GB in WORK, which can't be in /mnt/c. The kernel
# and the device tree go to build/guest. Needs git, a C and C++ compiler, bison, flex, cpio, bc and dtc.

set -euo pipefail
cd "$(dirname "$0")"
work=${WORK:-$HOME/linux}
out=$PWD/../../build/guest
version=2026.11
# Buildroot can't have spaces in either of these.
export PATH=/usr/sbin:/usr/bin:/sbin:/bin GLASSBOX=$work/glassbox
# What `uname -a` says of the build, so that it is the same everywhere
export KBUILD_BUILD_USER=glassbox KBUILD_BUILD_HOST=glassbox KBUILD_BUILD_VERSION=1
export KBUILD_BUILD_TIMESTAMP="2026-12-23 00:00 UTC"

mkdir -p "$work" "$out"
[ -d "$work/buildroot" ] ||
  git clone -q --depth 1 -b $version https://github.com/buildroot/buildroot "$work/buildroot"
# It takes every RISC-V processor to have a floating-point unit.
sed -i 's/^ifeq (\$(BR2_SOFT_FLOAT),y)/ifneq ($(BR2_RISCV_ISA_RVF),y)/' "$work/buildroot/package/uclibc/uclibc.mk"
rm -rf "$GLASSBOX"
cp -r . "$GLASSBOX"
chmod +x "$GLASSBOX/overlay/usr/bin/mandelbrot"

cd "$work/buildroot"
make O="$work/out" BR2_DEFCONFIG="$GLASSBOX/buildroot.config" defconfig > /dev/null
make O="$work/out" BR2_JLEVEL="$(nproc)" > "$work/build.log" 2>&1 ||
  { tail -20 "$work/build.log"; exit 1; }
cp "$work/out/images/Image" "$out/linux"
dtc -q -I dts -O dtb -S 2048 -o "$out/linux.dtb" "$GLASSBOX/glassbox.dts"
ls -l "$out/linux" "$out/linux.dtb"
