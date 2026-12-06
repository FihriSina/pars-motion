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
for cmd in grub-mkrescue qemu-system-x86_64 xorriso python3 mformat; do
  command -v "$cmd" >/dev/null || { echo "Eksik komut: $cmd. Sistem degistirilmedi." >&2; exit 1; }
done
font=/usr/share/grub/unicode.pf2
[[ -r "$font" ]] || { echo 'GRUB unicode.pf2 bulunamadi; sistem degistirilmedi.' >&2; exit 1; }
work=$(mktemp -d "${TMPDIR:-/tmp}/pars-grub-v7.XXXXXXXX")
trap 'rm -rf -- "$work"' EXIT
mkdir -p "$work/fonts"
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
set gfxterm_font="Pars V7 Terminal Regular $([[ "$resolution" == fullhd ]] && echo 16 || echo 14)"
terminal_output gfxterm
set theme="/boot/grub/themes/$profile/theme.txt"
export theme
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
  printf 'Tema V7: %s | Sanal firmware: %s | Istenen cozunurluk: %s\n' "$profile" "$mode" "$gfxmode"
  grub-mkrescue -o "$target/test.iso" "$root"
  printf 'QEMU aciliyor. Alt menuyu ve kaydirmayi da deneyebilirsiniz. Sonraki tema icin pencereyi kapatin.\n'
  qemu-system-x86_64 -no-user-config "${firmware[@]}" -m 512 -display gtk,gl=off -vga std -nic none -no-reboot -no-shutdown -boot order=d -cdrom "$target/test.iso"
done
