#!/usr/bin/env bash
# SPDX-License-Identifier: ISC
# Build and package a separate test kernel; never install it or update /boot.
set -euo pipefail
root=$(cd -- "$(dirname -- "$0")/.." && pwd)
# Optional verified tools unpacked in the workspace; no system installation.
if [[ -x "$root/build/toolchain/usr/bin/bc" && -x "$root/build/toolchain/usr/bin/bindgen" ]]; then
    export PATH="$root/build/toolchain/usr/bin:$PATH"
fi
if [[ -f "$root/build/toolchain/usr/lib/rustlib/src/rust/library/core/src/lib.rs" ]]; then
    export RUST_LIB_SRC="$root/build/toolchain/usr/lib/rustlib/src/rust/library"
fi
mode=${1:---build}
case "$mode" in --check|--prepare|--build) ;; *) echo 'Usage: build-test-kernel.sh [--check|--prepare|--build]' >&2; exit 2 ;; esac
cfg=${KCONFIG:-/usr/lib/modules/$(uname -r)/build/.config}
jobs=${JOBS:-4}
[[ "$jobs" =~ ^[1-9][0-9]*$ ]] || { echo 'JOBS must be positive' >&2; exit 1; }
[[ -f "$cfg" ]] || { echo "Missing kernel configuration: $cfg" >&2; exit 1; }
missing=0
tools=(gcc make bc flex bison openssl pkg-config pahole python3 patch tar zstd rg makepkg fakeroot flock)
if rg -q '^CONFIG_RUST=y$' "$cfg"; then
    tools+=(rustc bindgen)
fi
for tool in "${tools[@]}"; do
    if ! command -v "$tool" >/dev/null; then
        echo "Missing build dependency: $tool" >&2
        missing=1
    fi
done
if rg -q '^CONFIG_RUST=y$' "$cfg" && command -v rustc >/dev/null; then
    rust_library=${RUST_LIB_SRC:-$(rustc --print sysroot)/lib/rustlib/src/rust/library}
    if [[ ! -f "$rust_library/core/src/lib.rs" ]]; then
        echo 'Missing build dependency: Rust library sources (rust-src)' >&2
        missing=1
    fi
fi
if ! pkg-config --exists libelf openssl; then
    echo 'Missing development libraries: libelf and/or openssl' >&2
    missing=1
fi
[[ "$missing" -eq 0 ]] || {
    echo 'On this host the relevant packages are bc, rust-bindgen and rust-src.' >&2
    exit 1
}
[[ "$mode" != --check ]] || { echo 'Build dependencies available; no build or installation performed.'; exit 0; }

bash "$root/scripts/fetch-source.sh"
base="$root/build/test-kernel"
src="$base/source"
obj="$base/objects"
patchfile="$root/patches/0001-usb-core-bcm43569-short-config.patch"
mkdir -p "$base" "$root/evidence" "$root/dist"
exec 9>"$base/build.lock"
flock -n 9 || { echo 'A test kernel build is already running' >&2; exit 1; }
if [[ ! -f "$base/source.prepared" ]]; then
    mkdir -p "$src"
    tar -xzf "$root/downloads/linux-v7.2.11-zen1.tar.gz" --strip-components=1 -C "$src"
    patch --directory="$src" --strip=1 --input="$patchfile"
    sha256sum "$patchfile" > "$base/source.prepared"
else
    sha256sum --check "$base/source.prepared"
fi
mkdir -p "$obj"
if [[ ! -f "$obj/.config" ]]; then
    cp "$cfg" "$obj/.config"
    cp "$cfg" "$base/config.base"
    "$src/scripts/config" --file "$obj/.config" \
        --set-str LOCALVERSION '-bcm43569-test1' --disable LOCALVERSION_AUTO
fi
make --no-print-directory -C "$src" O="$obj" LOCALVERSION= olddefconfig
if rg -q '^CONFIG_RUST=y$' "$base/config.base"; then
    rg -q '^CONFIG_RUST=y$' "$obj/.config" || {
        echo 'Rust was disabled during configuration; investigate toolchain compatibility before proceeding.' >&2; exit 1;
    }
fi
release=$(make --no-print-directory -s -C "$src" O="$obj" LOCALVERSION= kernelrelease)
[[ "$release" == 7.2.11-zen1-bcm43569-test1 ]] || {
    echo "Unexpected test release: $release" >&2; exit 1;
}
printf '%s\n' "$release" > "$base/kernel.release"
diff -u "$base/config.base" "$obj/.config" > "$root/evidence/test-kernel-config.diff" || [[ $? -eq 1 ]]
[[ "$mode" != --prepare ]] || { echo "Prepared isolated source and configuration in $base"; exit 0; }
make --no-print-directory -j"$jobs" -C "$src" O="$obj" LOCALVERSION= \
    KBUILD_BUILD_USER=brcmfmac-usb-fix KBUILD_BUILD_HOST=test bzImage modules \
    2>&1 | tee "$root/evidence/test-kernel-build.log"
(
    cd "$root/packaging"
    BCM43569_PROJECT_ROOT="$root" PKGDEST="$root/dist" \
        BUILDDIR="$root/build/makepkg-test-kernel" makepkg --force
)
echo 'Test package created under dist/. No package was installed and /boot was not changed.'
