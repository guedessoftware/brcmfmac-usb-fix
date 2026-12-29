#!/usr/bin/env bash
# SPDX-License-Identifier: ISC
set -euo pipefail
root=$(cd -- "$(dirname -- "$0")/.." && pwd)
src=${1:-"$root/source/zen-kernel-7.2.11-zen1"}
kver=${KVER:-$(uname -r)}
kdir=${KDIR:-/usr/lib/modules/$kver/build}
[[ $(cat "$kdir/include/config/kernel.release") == "$kver" ]] || {
    echo 'Headers do not match KVER' >&2; exit 1;
}
[[ -f "$src/drivers/usb/core/config.c" ]] || {
    echo 'Run scripts/fetch-source.sh first, or pass the source directory' >&2; exit 1;
}
mkdir -p "$root/build/core" "$root/build/brcm80211"
# Only build copies are patched. Original source and system driver stay intact.
cp "$src/drivers/usb/core/"*.h "$root/build/core/"
cp "$src/drivers/usb/core/config.c" "$root/build/core/config.c"
cp -a "$src/drivers/net/wireless/broadcom/brcm80211/". "$root/build/brcm80211/"
python3 "$root/scripts/apply-patches.py" "$root/build"
printf 'obj-m := config.o\n' > "$root/build/core/Makefile"
# USB core is built in on this machine. Compile its modified object, not a
# replacement usbcore module with unresolved private symbols.
make -C "$kdir" M="$root/build/core" W=1 config.o
# Preserve the flags normally inherited from brcm80211/Makefile.
extra=()
if rg -q '^CONFIG_BRCMDBG=y$' "$kdir/.config"; then
    extra+=(KCFLAGS=-DDEBUG)
fi
make -C "$kdir" M="$root/build/brcm80211/brcmfmac" W=1 "${extra[@]}" -j"${JOBS:-4}" modules
