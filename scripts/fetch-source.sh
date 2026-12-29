#!/usr/bin/env bash
# SPDX-License-Identifier: ISC
set -euo pipefail
root=$(cd -- "$(dirname -- "$0")/.." && pwd)
cd "$root"
mkdir -p downloads source
archive=downloads/linux-v7.2.11-zen1.tar.gz
if [[ ! -f "$archive" ]]; then
    curl --fail --location --retry 3 \
        https://codeload.github.com/zen-kernel/zen-kernel/tar.gz/refs/tags/v7.2.11-zen1 \
        -o "$archive.partial"
    mv "$archive.partial" "$archive"
fi
sha256sum --check evidence/source-archive.sha256
# This checksum records the downloaded archive. It is not a substitute for
# verifying a signed upstream Git tag when preparing an upstream submission.
if [[ ! -d source/zen-kernel-7.2.11-zen1 ]]; then
    tar -xzf "$archive" -C source
fi
cmp vendor/brcmfmac-usb.c source/zen-kernel-7.2.11-zen1/drivers/net/wireless/broadcom/brcm80211/brcmfmac/usb.c
cmp vendor/usb-core-config.c source/zen-kernel-7.2.11-zen1/drivers/usb/core/config.c
