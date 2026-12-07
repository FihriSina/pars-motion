#!/usr/bin/env bash
# Visual lab only: no host boot configuration, devices, or boot entries are used.
set -euo pipefail
if [[ $EUID -eq 0 ]]; then echo 'Bu testi sudo olmadan calistirin.' >&2; exit 1; fi
base=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
profile=${1:-pars-glass}
mapfile -t ALL_PROFILES < <(python3 - "$base/pars_motion/grub_preview/profiles.json" <<'PYPROFILES'
import json,sys
for key in json.load(open(sys.argv[1])):print(key)
PYPROFILES
)
if [[ "$profile" == all ]]; then profiles=("${ALL_PROFILES[@]}"); else
  profiles=(); for name in "${ALL_PROFILES[@]}"; do [[ "$profile" != "$name" ]] || profiles=("$profile"); done
  [[ ${#profiles[@]} -eq 1 ]] || { echo "Gecerli temalar: ${ALL_PROFILES[*]}" >&2; exit 2; }
fi
# The selected mode is requested only inside QEMU. No live GRUB settings change.
resolution=${2:-standard}
case "$resolution" in
  fullhd|1920x1080) resolution=fullhd; gfxmode=1920x1080; theme_dir=themes_hd;;
  standard|1024x768) resolution=standard; gfxmode=1024x768; theme_dir=themes;;
  *) echo 'Cozunurluk: fullhd (1920x1080) veya standard (1024x768)' >&2; exit 2;;
esac
[[ $# -le 2 ]] || { echo 'Kullanim: bash pars-grub-vm-test.sh [all|tema] [fullhd|standard]' >&2; exit 2; }
for cmd in grub-mkrescue grub-mkfont qemu-system-x86_64 xorriso python3 mformat; do
  command -v "$cmd" >/dev/null || { echo "Eksik komut: $cmd. Sistem degistirilmedi." >&2; exit 1; }
done
font=/usr/share/grub/unicode.pf2
[[ -r "$font" ]] || { echo 'GRUB unicode.pf2 bulunamadi; sistem degistirilmedi.' >&2; exit 1; }
work=$(mktemp -d "${TMPDIR:-/tmp}/pars-grub-v9.XXXXXXXX")
trap 'rm -rf -- "$work"' EXIT
mkdir -p "$work/fonts" "$work/keyboard"
# Use the first configured KDE/system XKB layout for the disposable VM only.
PYTHONPATH="$base" python3 - "$work/keyboard/system.gkb" <<'PYKEYMAP'
from pathlib import Path
import sys
from pars_motion.grub_keyboard import build_keymap, first_system_layout
layout = first_system_layout()
if layout is None:
    print("No first system XKB layout found; retaining the firmware keyboard layout.")
else:
    build_keymap(layout, Path(sys.argv[1]))
    print("QEMU first system keyboard:", layout.label, "[" + layout.source + "]")
PYKEYMAP
# Generate and verify the same local PF2 fonts as native staging.
PYTHONPATH="$base" python3 - "$work/fonts" "$resolution" <<'PYFONTS'
from pathlib import Path
from pars_motion.grub_native import font_files
import sys
for name,data in font_files(Path('/'),sys.argv[2]).items():(Path(sys.argv[1])/name).write_bytes(data)
print('Local proportional PF2 fonts verified.')
PYFONTS
cp -- "$font" "$work/fonts/unicode.pf2"
# Prefer UEFI, matching the target. Only the temporary NVRAM copy is writable.
mode=BIOS; code=''; vars=''
for suffix in _4M ''; do
  c="/usr/share/OVMF/OVMF_CODE${suffix}.fd"; v="/usr/share/OVMF/OVMF_VARS${suffix}.fd"
  if [[ -r "$c" && -r "$v" && -d /usr/lib/grub/x86_64-efi ]]; then
    code=$c; vars=$v; mode=UEFI; break
  fi
done
if [[ $mode == BIOS && ! -d /usr/lib/grub/i386-pc ]]; then
  echo 'Uygun sanal firmware bulunamadi. Sistem degistirilmedi.' >&2; exit 1
fi
for profile in "${profiles[@]}"; do
  src="$base/pars_motion/grub_preview/$theme_dir/$profile"
  [[ -f "$src/theme.txt" ]] || { echo "Tema bulunamadi: $profile" >&2; exit 1; }
  target="$work/$profile"; root="$target/iso"
  mkdir -p "$root/boot/grub/themes" "$root/boot/grub/fonts"
  cp -R -- "$src" "$root/boot/grub/themes/$profile"
  cp -- "$work/fonts/"*.pf2 "$root/boot/grub/fonts/"
  keyboard_cfg=''
  if [[ -s "$work/keyboard/system.gkb" ]]; then
    mkdir -p "$root/boot/grub/keymaps"
    cp -- "$work/keyboard/system.gkb" "$root/boot/grub/keymaps/system.gkb"
    keyboard_cfg=$'if insmod keylayouts; then\n  if insmod at_keyboard; then\n    if terminal_input at_keyboard; then\n      keymap /boot/grub/keymaps/system.gkb\n    elif insmod usb_keyboard; then\n      if terminal_input usb_keyboard; then keymap /boot/grub/keymaps/system.gkb; fi\n    fi\n  elif insmod usb_keyboard; then\n    if terminal_input usb_keyboard; then keymap /boot/grub/keymaps/system.gkb; fi\n  fi\nfi'
  fi
  color_pair=$(PYTHONPATH="$base" python3 - "$profile" <<'PYCOLOR'
from pars_motion.grub_native import terminal_colors
import sys
print('\t'.join(terminal_colors(sys.argv[1])))
PYCOLOR
)
  IFS=$'\t' read -r normal_color highlight_color <<< "$color_pair"
  terminal_colors="set color_normal=$normal_color"$'\n'"set color_highlight=$highlight_color"
  terminal_background=background.png
  if [[ "$profile" == pars-motion || "$profile" == pars-motion-secure ]]; then
    terminal_background=terminal-background.png
    terminal_theme_lines=$(printf 'set theme="/boot/grub/themes/%s/theme.txt"\nexport theme\nbackground_image "/boot/grub/themes/%s/%s"\n' "$profile" "$profile" "$terminal_background")
  else
    terminal_theme_lines=$(printf 'background_image "/boot/grub/themes/%s/%s"\nset theme="/boot/grub/themes/%s/theme.txt"\nexport theme\n' "$profile" "$terminal_background" "$profile")
  fi
  cat > "$root/boot/grub/grub.cfg" <<CFG
set timeout=-1
set default=0
set gfxmode=$gfxmode
insmod all_video
insmod gfxterm
insmod gfxmenu
insmod png
loadfont /boot/grub/fonts/unicode.pf2
loadfont /boot/grub/fonts/menu.pf2
loadfont /boot/grub/fonts/title.pf2
loadfont /boot/grub/fonts/caption.pf2
loadfont /boot/grub/fonts/terminal.pf2
${keyboard_cfg}
set gfxterm_font="Pars V9 Terminal Regular $([[ "$resolution" == fullhd ]] && echo 20 || echo 16)"
terminal_output gfxterm
# Select the terminal-only wallpaper after the theme for the two branded reference profiles.
# Other profiles retain their original wallpaper and command order.
insmod gfxmenu
insmod png
${terminal_colors}
${terminal_theme_lines}
menuentry 'Pardus GNU/Linux' --class pardus --class gnu-linux --class gnu --class os {
  echo 'Visual test only - no operating system is started.'
  sleep 2
}
submenu 'Advanced options for Pardus GNU/Linux' {
  menuentry 'Pardus GNU/Linux, with Linux 6.12.118+deb13-amd64' --class pardus { echo 'Test only'; sleep 2; }
  menuentry 'Pardus GNU/Linux, with Linux 6.12.118+deb13-amd64 (recovery mode)' --class pardus { echo 'Test only'; sleep 2; }
  menuentry 'Pardus GNU/Linux, with Linux 6.12.117+deb13-amd64' --class pardus { echo 'Test only'; sleep 2; }
  menuentry 'Pardus GNU/Linux, with Linux 6.12.117+deb13-amd64 (recovery mode)' --class pardus { echo 'Test only'; sleep 2; }
  menuentry 'Pardus GNU/Linux, with Linux 6.12.115+deb13.1-amd64' --class pardus { echo 'Test only'; sleep 2; }
  menuentry 'Pardus GNU/Linux, with Linux 6.12.115+deb13.1-amd64 (recovery mode)' --class pardus { echo 'Test only'; sleep 2; }
}
menuentry 'UEFI Firmware Settings' { echo 'Test only'; sleep 2; }
CFG
  if [[ -x /usr/bin/grub-script-check ]]; then /usr/bin/grub-script-check "$root/boot/grub/grub.cfg";
  elif [[ -x /usr/sbin/grub-script-check ]]; then /usr/sbin/grub-script-check "$root/boot/grub/grub.cfg"; fi
  firmware=()
  if [[ $mode == UEFI ]]; then
    cp -- "$vars" "$target/OVMF_VARS.fd"
    firmware=(-machine q35 -drive "if=pflash,format=raw,readonly=on,file=$code" -drive "if=pflash,format=raw,file=$target/OVMF_VARS.fd")
  fi
  printf 'Tema V9: %s | Sanal firmware: %s | Istenen cozunurluk: %s\n' "$profile" "$mode" "$gfxmode"
  grub-mkrescue -o "$target/test.iso" "$root"
  printf 'QEMU aciliyor; ana menu, Advanced options, uzun girdiler, e ve c ekranlarini deneyin.\n'
  printf 'e/c ekranlarinda g p q y j ve Turkce karakterlerin altini; klavye duzeninin ilk sistem duzeni oldugunu kontrol edin; Esc ile cikis.\n'
  printf 'Bu yalnizca gecici ISO/QEMU testidir; ana bilgisayar yeniden baslatilmaz ve diske yazilmaz.\n'
  qemu-system-x86_64 -name "Pars Motion V9 GRUB preview" -no-user-config "${firmware[@]}" -m 512 -display gtk,gl=off -vga std -nic none -no-reboot -no-shutdown -boot order=d -cdrom "$target/test.iso"
done
