#!/usr/bin/env bash
# Visual lab only: no host boot configuration, devices, or boot entries are used.
set -euo pipefail
if [[ $EUID -eq 0 ]]; then echo 'Bu testi sudo olmadan calistirin.' >&2; exit 1; fi
base=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
profile=${1:-pars-glass}
case "$profile" in
  all) profiles=(ice-glass azure-modern pars-glass oled-black);;
  pars-glass|ice-glass|azure-modern|oled-black) profiles=("$profile");;
  *) echo 'Tema: all, pars-glass, ice-glass, azure-modern, oled-black' >&2; exit 2;;
esac
for cmd in grub-mkrescue grub-mkfont qemu-system-x86_64 xorriso python3 mformat; do
  command -v "$cmd" >/dev/null || { echo "Eksik komut: $cmd. Sistem degistirilmedi." >&2; exit 1; }
done
font=/usr/share/grub/unicode.pf2
[[ -r "$font" ]] || { echo 'GRUB unicode.pf2 bulunamadi; sistem degistirilmedi.' >&2; exit 1; }
regular=''
for path in /usr/share/fonts/truetype/dejavu/DejaVuSans.ttf /usr/share/fonts/truetype/liberation2/LiberationSans-Regular.ttf /usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf /usr/share/fonts/truetype/noto/NotoSans-Regular.ttf; do
  if [[ -r "$path" ]]; then regular=$path; break; fi
done
[[ -n "$regular" ]] || { echo 'Yerel Sans yazi tipi bulunamadi; sistem degistirilmedi.' >&2; exit 1; }
work=$(mktemp -d "${TMPDIR:-/tmp}/pars-grub-v2.XXXXXXXX")
trap 'rm -rf -- "$work"' EXIT
mkdir -p "$work/fonts"
# Fonts are generated from the host's installed regular font into a private temp dir.
# GRUB selects fonts using the embedded NAME, not the filename.
range=0x20-0x024f,0x2000-0x206f,0x2190-0x21ff
grub-mkfont -n 'Pars Menu' -s 20 -r "$range" -o "$work/fonts/menu.pf2" "$regular"
grub-mkfont -n 'Pars Title' -b -s 42 -r "$range" -o "$work/fonts/title.pf2" "$regular"
grub-mkfont -n 'Pars Caption' -s 16 -r "$range" -o "$work/fonts/caption.pf2" "$regular"
python3 - "$work/fonts" <<'PY'
from pathlib import Path
import sys, struct
root=Path(sys.argv[1])
for fname, expected in [('menu.pf2','Pars Menu Regular 20'),('title.pf2','Pars Title Bold 42'),('caption.pf2','Pars Caption Regular 16')]:
    data=(root/fname).read_bytes(); pos=0; sections={}
    while pos+8<=len(data):
        tag=data[pos:pos+4]; size=struct.unpack_from('>I',data,pos+4)[0];pos+=8
        if tag==b'DATA':break
        if size>len(data)-pos:raise SystemExit('Invalid PF2 '+fname)
        sections[tag]=data[pos:pos+size];pos+=size
    if sections.get(b'FILE')!=b'PFF2' or sections.get(b'NAME',b'').rstrip(b'\0').decode('ascii')!=expected:
        raise SystemExit('Unexpected PF2 name: '+fname)
    chars=sections.get(b'CHIX',b'')
    codes={struct.unpack_from('>I',chars,i)[0] for i in range(0,len(chars)-8,9)}
    required=set(map(ord,'Pars GNU/LinuxÖnyükleme menüsüSeçimBaşlatDüzenleKomut satırı'))
    if not required<=codes: raise SystemExit('Font missing required glyphs: '+fname)
print('PF2 font names and Turkish characters verified.')
PY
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
  src="$base/pars_motion/grub_preview/themes/$profile"
  [[ -f "$src/theme.txt" ]] || { echo "Tema bulunamadi: $profile" >&2; exit 1; }
  target="$work/$profile"; root="$target/iso"
  mkdir -p "$root/boot/grub/themes" "$root/boot/grub/fonts"
  cp -R -- "$src" "$root/boot/grub/themes/$profile"
  cp -- "$work/fonts/"*.pf2 "$root/boot/grub/fonts/"
  cat > "$root/boot/grub/grub.cfg" <<CFG
set timeout=-1
set default=0
set gfxmode=1024x768
insmod all_video
insmod gfxterm
insmod gfxmenu
insmod png
loadfont /boot/grub/fonts/unicode.pf2
loadfont /boot/grub/fonts/menu.pf2
loadfont /boot/grub/fonts/title.pf2
loadfont /boot/grub/fonts/caption.pf2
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
  printf 'Tema V2: %s | Sanal firmware: %s | Cozunurluk: 1024x768\n' "$profile" "$mode"
  grub-mkrescue -o "$target/test.iso" "$root"
  printf 'QEMU aciliyor. Alt menuyu ve kaydirmayi da deneyebilirsiniz. Sonraki tema icin pencereyi kapatin.\n'
  qemu-system-x86_64 "${firmware[@]}" -m 256 -vga std -nic none -no-reboot -boot order=d -cdrom "$target/test.iso"
done
