#!/usr/bin/env bash
# SPDX-License-Identifier: ISC
set -euo pipefail
root=$(cd -- "$(dirname -- "$0")/.." && pwd)
src="$root/source/zen-kernel-7.2.11-zen1/drivers/net/wireless/broadcom/brcm80211"
kdir="$root/build/test-kernel/objects"
release=7.2.11-zen1-bcm43569-test1
case ${1:---tested} in
    --tested)
        out="$root/build/postboot"
        patchfile="$root/patches/hardware-tested/0003-v1-brcmfmac-postboot.patch"
        packaging="$root/packaging/postboot"
        hashes="$root/evidence/postboot-module.sha256"
        ;;
    --candidate)
        out="$root/build/postboot-review"
        patchfile="$root/patches/0003-brcmfmac-bcm43569-postboot-init.patch"
        packaging="$root/packaging/postboot-review"
        hashes="$root/evidence/wcc-v2-module.sha256"
        ;;
    *) echo 'Usage: build-postboot-module.sh [--tested|--candidate]' >&2; exit 2 ;;
esac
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
    "$patchfile"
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
    > "$hashes"
echo 'Signed test module built; no installed module was changed.'
(
    cd "$packaging"
    BCM43569_PROJECT_ROOT="$root" PKGDEST="$root/dist" \
        BUILDDIR="$out/makepkg" makepkg --force
)
