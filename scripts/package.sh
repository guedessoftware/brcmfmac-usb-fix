#!/usr/bin/env bash
# SPDX-License-Identifier: ISC
set -euo pipefail
root=$(cd -- "$(dirname -- "$0")/.." && pwd)
cd "$root"
mkdir -p dist
tar --exclude='__pycache__' --exclude='*.pyc' --exclude='local-*' \
    -czf dist/brcmfmac-usb-fix-experimental.tar.gz \
    README.md README.en.md CONTRIBUTING.md LICENSE.md LICENSES Makefile .gitignore .gitattributes .github docs \
    patches module scripts tests vendor evidence packaging
shopt -s nullglob
artifacts=(dist/brcmfmac-usb-fix-experimental.tar.gz dist/linux-zen-bcm43569-test-*.pkg.tar.zst dist/brcmfmac-bcm43569-test1-*.pkg.tar.zst)
sha256sum "${artifacts[@]}" > dist/SHA256SUMS
