#!/bin/bash
# Builds Doom for the machine, and gets Freedoom's levels and pictures for it. Downloads 24 MB.
# Needs git, curl, unzip and gcc-riscv64-unknown-elf. The results go to build/guest: doom,
# freedoom1.wad and freedoom2.wad.

set -euo pipefail
cd "$(dirname "$0")/../.."

commit=e257a09527062bfb986b6e5e0780839b6cbd5b71
doom=build/doomgeneric
freedoom=freedoom-0.13.0
checksum=3f9b264f3e3ce503b4fb7f6bdcb1f419d93c7b546f4df3e874dd878db9688f59
out=build/guest

if [ ! -d $doom ]; then
  git init -q $doom
  git -C $doom fetch -q --depth 1 https://github.com/ozkl/doomgeneric $commit
  git -C $doom checkout -q FETCH_HEAD
fi
[ "$(git -C $doom rev-parse HEAD)" = $commit ] || { echo "$doom is not at $commit" >&2; exit 1; }

if [ ! -f build/$freedoom.zip ]; then
  curl -fL --no-progress-meter -o build/$freedoom.zip.part \
    https://github.com/freedoom/freedoom/releases/download/v0.13.0/$freedoom.zip
  echo "$checksum  build/$freedoom.zip.part" | sha256sum --check --quiet
  mv build/$freedoom.zip.part build/$freedoom.zip
fi
mkdir -p $out
unzip -joq build/$freedoom.zip "$freedoom/freedoom1.wad" "$freedoom/freedoom2.wad" -d $out

# Doom's own files. guest/doom/platform.c has what i_timer.c and w_file_stdc.c would do.
files="dummy am_map doomdef doomstat dstrings d_event d_items d_iwad d_loop d_main d_mode d_net
  f_finale f_wipe g_game hu_lib hu_stuff info i_cdmus i_endoom i_joystick i_scale i_sound i_system
  memio m_argv m_bbox m_cheat m_config m_controls m_fixed m_menu m_misc m_random p_ceilng p_doors
  p_enemy p_floor p_inter p_lights p_map p_maputl p_mobj p_plats p_pspr p_saveg p_setup p_sight
  p_spec p_switch p_telept p_tick p_user r_bsp r_data r_draw r_main r_plane r_segs r_sky r_things
  sha1 sounds statdump st_lib st_stuff s_sound tables v_video wi_stuff w_checksum w_file w_main
  w_wad z_zone i_input i_video doomgeneric"

objects=build/doom
rm -rf $objects
mkdir -p $objects

compile() {
  riscv64-unknown-elf-gcc -march=rv32im_zifencei -mabi=ilp32 -mcmodel=medany -O2 \
    -DCMAP256 -DDOOMGENERIC_RESX=320 -DDOOMGENERIC_RESY=200 -DNORMALUNIX -DLINUX \
    -isystem guest/doom/include "$@"
}
export -f compile

# Doom was written for x86, where char is signed, and for compilers that allowed more.
printf '%s\n' $files | xargs -P "$(nproc)" -I{} bash -c 'compile "$@"' _ \
  -std=gnu99 -fpermissive -w -fsigned-char -fwrapv -fno-strict-aliasing \
  -c $doom/doomgeneric/{}.c -o $objects/{}.o
compile -std=gnu11 -Wall -Wextra -ffreestanding -fno-strict-aliasing -iquote guest/doom \
  -iquote $doom/doomgeneric -c guest/doom/platform.c -o $objects/platform.o
compile -std=gnu11 -Wall -Wextra -ffreestanding -fno-tree-loop-distribute-patterns \
  -iquote guest/doom -c guest/doom/libc.c -o $objects/libc.o

# start.S comes first, then everything else, with libgcc for 64-bit division.
compile -static -nostdlib -nostartfiles -T guest/link.ld -Wl,--no-warn-rwx-segments \
  guest/start.S $objects/*.o -lgcc -o $out/doom
echo "built $out/doom"
