#!/usr/bin/env bash
# SPDX-License-Identifier: ISC
set -euo pipefail
root=$(cd -- "$(dirname -- "$0")/.." && pwd)
src="$root/source/zen-kernel-7.2.11-zen1/drivers/net/wireless/broadcom/brcm80211"
kdir="$root/build/test-kernel/objects"
out="$root/build/postboot"
release=7.2.11-zen1-bcm43569-test1
[[ $(cat "$kdir/include/config/kernel.release") == "$release" ]] || {
    echo 'The matching test-kernel build tree is required.' >&2; exit 1;
}
if [[ -d "$root/build/toolchain/usr/bin" ]]; then
    export PATH="$root/build/toolchain/usr/bin:$PATH"
fi
if [[ -d "$root/build/toolchain/usr/lib/rustlib/src/rust/library" ]]; then
    export RUST_LIB_SRC="$root/build/toolchain/usr/lib/rustlib/src/rust/library"
fi
mkdir -p "$out/brcm80211" "$out/module"
cp -a "$src/". "$out/brcm80211/"
patch --batch --forward "$out/brcm80211/brcmfmac/usb.c" \
    "$root/patches/0003-brcmfmac-bcm43569-postboot-init.patch"
flags=()
if rg -q '^CONFIG_BRCMDBG=y$' "$kdir/.config"; then flags+=(KCFLAGS=-DDEBUG); fi
make -C "$kdir" M="$out/brcm80211/brcmfmac" W=1 "${flags[@]}" -j"${JOBS:-4}" modules
cp "$out/brcm80211/brcmfmac/brcmfmac.ko" "$out/module/brcmfmac.ko"
strip --strip-debug "$out/module/brcmfmac.ko"
"$kdir/scripts/sign-file" sha512 "$kdir/certs/signing_key.pem" \
    "$kdir/certs/signing_key.x509" "$out/module/brcmfmac.ko"
zstd -q -f -10 "$out/module/brcmfmac.ko" -o "$out/module/brcmfmac.ko.zst"
[[ $(modinfo -F vermagic "$out/module/brcmfmac.ko.zst") == "$release "* ]]
[[ $(modinfo -F sig_key "$out/module/brcmfmac.ko.zst") == \
   $(modinfo -F sig_key -k "$release" brcmfmac) ]] || {
    echo 'Module certificate differs from the installed test-kernel certificate.' >&2; exit 1;
}
sha256sum "$out/module/brcmfmac.ko" "$out/module/brcmfmac.ko.zst" \
    > "$root/evidence/postboot-module.sha256"
echo 'Signed test module built; no installed module was changed.'
(
    cd "$root/packaging/postboot"
    BCM43569_PROJECT_ROOT="$root" PKGDEST="$root/dist" \
        BUILDDIR="$root/build/makepkg-postboot" makepkg --force
)
