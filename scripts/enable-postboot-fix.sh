#!/usr/bin/env bash
# SPDX-License-Identifier: ISC
# Opt-in installer for the test-kernel-only module override. Stock kernels stay intact.
set -euo pipefail
root=$(cd -- "$(dirname -- "$0")/.." && pwd)
release=7.2.11-zen1-bcm43569-test1
pkgname=brcmfmac-bcm43569-test1
pkg="$root/dist/$pkgname-0.2.0-1-x86_64.pkg.tar.zst"
image=/boot/initramfs-linux-zen-bcm43569-test.img
fallback=/boot/initramfs-linux-zen-bcm43569-test-fallback.img
mode=${1:---install}
[[ $EUID -eq 0 ]] || { echo 'Execute este script com sudo no terminal.' >&2; exit 1; }
[[ -d "/usr/lib/modules/$release" ]] || { echo 'Kernel de teste não instalado.' >&2; exit 1; }
if [[ "$mode" == --candidate ]]; then
    pkg="$root/dist/$pkgname-0.2.1-1-x86_64.pkg.tar.zst"
    mode=--install
    echo 'Selecionado candidato v2 (0.2.1); sua validação em hardware ainda está pendente.'
fi
case "$mode" in
    --install)
        [[ -f "$pkg" ]] || { echo "Pacote não encontrado: $pkg" >&2; exit 1; }
        pacman -U "$pkg"
        ;;
    --rollback)
        pacman -R "$pkgname"
        ;;
    *) echo 'Uso: enable-postboot-fix.sh [--install|--candidate|--rollback]' >&2; exit 2 ;;
esac
depmod -a "$release"
selected=$(readlink -f "$(modinfo -k "$release" -n brcmfmac)")
if [[ "$mode" == --install ]]; then
    [[ "$selected" == "/usr/lib/modules/$release/updates/brcmfmac.ko.zst" ]] || {
        echo "depmod selecionou um caminho inesperado: $selected" >&2; exit 1;
    }
else
    [[ "$selected" == "/usr/lib/modules/$release/kernel/"* ]] || {
        echo "Rollback selecionou um caminho inesperado: $selected" >&2; exit 1;
    }
fi
# Include both halves of the driver even when the adapter was unbound during boot.
# Only images belonging to the separate test kernel are regenerated.
dracut --force --hostonly --add-drivers 'brcmfmac brcmfmac_wcc' --kver "$release" "$image"
if [[ -f "$fallback" ]]; then
    dracut --force --no-hostonly --omit 'network rdma cifs nfs' \
        --add-drivers 'brcmfmac brcmfmac_wcc' --kver "$release" "$fallback"
fi
if [[ "$mode" == --rollback ]]; then
    echo 'Driver em disco restaurado. Reinicie no kernel desejado para concluir o rollback.'
    exit 0
fi
[[ $(uname -r) == "$release" ]] || {
    echo "Atualização preparada. Inicie $release para validar."; exit 0;
}
# Preserve any working brcmfmac connection. The update will apply at the next boot.
if python3 "$root/scripts/check-live.py" --has-brcmfmac-interface; then
    echo 'Interface brcmfmac já existe; conexão preservada. Atualização valerá no próximo boot.'
    python3 "$root/scripts/check-live.py"
    exit 0
fi
for holder in /sys/module/brcmfmac/holders/*; do
    [[ -e "$holder" ]] || continue
    [[ $(basename "$holder") == brcmfmac_wcc ]] || {
        echo 'Outro módulo usa brcmfmac. Atualização preparada; reinicie para validar.'; exit 0;
    }
done
if [[ -d /sys/module/brcmfmac_wcc ]]; then rmmod brcmfmac_wcc; fi
if [[ -d /sys/module/brcmfmac ]]; then rmmod brcmfmac; fi
modprobe brcmfmac
for ((attempt=0; attempt<30; attempt++)); do
    if python3 "$root/scripts/check-live.py" --has-brcmfmac-interface; then break; fi
    sleep 1
done
python3 "$root/scripts/check-live.py"
