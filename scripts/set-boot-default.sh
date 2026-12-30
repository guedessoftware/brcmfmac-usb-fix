#!/usr/bin/env bash
# SPDX-License-Identifier: ISC
# Change only GRUB preference; keep both kernel images and modules intact.
set -euo pipefail
root=$(cd -- "$(dirname -- "$0")/.." && pwd)
release=7.2.11-zen1-bcm43569-test1
case ${1:---test} in
    --test) kernel=vmlinuz-linux-zen-bcm43569-test
            initrd=initramfs-linux-zen-bcm43569-test.img
            alternative=vmlinuz-linux-zen ;;
    --stock) kernel=vmlinuz-linux-zen
             initrd=initramfs-linux-zen.img
             alternative=vmlinuz-linux-zen-bcm43569-test ;;
    *) echo 'Uso: set-boot-default.sh [--test|--stock]' >&2; exit 2 ;;
esac
[[ $EUID -eq 0 ]] || { echo 'Execute este script com sudo no terminal.' >&2; exit 1; }
for command in grub-mkconfig grub-script-check grub-editenv python3 flock; do
    command -v "$command" >/dev/null
done
for file in "/boot/$kernel" "/boot/$initrd" "/boot/$alternative" /boot/grub/grub.cfg; do
    [[ -s "$file" ]] || { echo "Arquivo ausente ou vazio: $file" >&2; exit 1; }
done
if [[ "$kernel" == vmlinuz-linux-zen-bcm43569-test ]]; then
    case $(modinfo -k "$release" -F srcversion brcmfmac) in
        22040D130FD68DE79F7EBEC|4F219B17601CA61BD5E05DC) ;;
        *) echo 'O módulo corretivo esperado não está selecionado. Execute enable-postboot-fix.sh primeiro.' >&2
           exit 1 ;;
    esac
fi
umask 077
state=/var/lib/brcmfmac-usb-fix
mkdir -p "$state"
exec 9>"$state/boot-default.lock"
flock -n 9 || { echo 'Outra alteração do GRUB está em andamento.' >&2; exit 1; }
backup=$(mktemp -d "$state/grub-$(date +%Y%m%d-%H%M%S)-XXXXXX")
config=/etc/default/grub.d/99-brcmfmac-usb-test.cfg
[[ ! -L "$config" ]] || { echo 'Drop-in é um link simbólico; alteração recusada.' >&2; exit 1; }
cp -a /boot/grub/grub.cfg "$backup/grub.cfg"
if [[ -e "$config" ]]; then cp -a "$config" "$backup/dropin.cfg"; fi
if [[ -f /boot/grub/grubenv ]]; then
    cp -a /boot/grub/grubenv "$backup/grubenv"
    grub-editenv /boot/grub/grubenv list > "$backup/grubenv-list.txt"
    if grep -qE '^next_entry=.+$' "$backup/grubenv-list.txt"; then
        echo 'Há uma seleção de boot único pendente no grubenv; nenhuma preferência foi alterada.' >&2
        exit 1
    fi
fi
candidate=$(mktemp /boot/grub/.brcmfmac-menu-XXXXXX)
committed=0
cleanup() {
    if [[ $committed -eq 0 ]]; then
        if [[ -e "$backup/dropin.cfg" ]]; then
            cp -a "$backup/dropin.cfg" "$config"
        else
            rm -f "$config"
        fi
        echo 'Alteração cancelada; configuração anterior preservada.' >&2
    fi
    rm -f "$candidate" "$candidate.new"
}
trap cleanup EXIT
mkdir -p /etc/default/grub.d
cat > "$config" <<EOF
# SPDX-License-Identifier: ISC
# Kernel preference explicitly selected by the user; rollback: --stock.
GRUB_TOP_LEVEL="/boot/$kernel"
GRUB_DEFAULT=0
GRUB_SAVEDEFAULT=false
GRUB_TIMEOUT_STYLE=menu
GRUB_TIMEOUT=5
EOF
chmod 644 "$config"
grub-mkconfig -o "$candidate"
grub-script-check "$candidate"
python3 "$root/scripts/verify-grub-default.py" "$candidate" \
    --kernel "$kernel" --initrd "$initrd" --fallback "$alternative"
chmod --reference=/boot/grub/grub.cfg "$candidate"
chown --reference=/boot/grub/grub.cfg "$candidate"
mv -f "$candidate" /boot/grub/grub.cfg
committed=1
echo "Padrão de boot configurado: $kernel"
echo "Backup: $backup"
echo 'O sistema não foi reiniciado. Os dois kernels continuam disponíveis no menu.'
