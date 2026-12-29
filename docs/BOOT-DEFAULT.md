# Kernel corrigido como padrão do GRUB

Em 2026-12-29, o usuário executou `scripts/set-boot-default.sh` com sucesso.
A entrada 0 passou a carregar `/boot/vmlinuz-linux-zen-bcm43569-test`, com
o initramfs correspondente. O kernel distribuído `/boot/vmlinuz-linux-zen`
continua no menu, assim como Windows e snapshots. A mudança do menu foi aplicada sem reiniciar; depois o reboot das 19:34
confirmou kernel corrigido e inicialização automática do Wi-Fi.

O script usa GRUB_TOP_LEVEL, já suportado neste Garuda, define GRUB_DEFAULT=0
e mantém o menu visível por cinco segundos. Não executa grub-install nem altera
a ordem de boot da UEFI. Antes da substituição, gera um menu candidato,
executa grub-script-check e verifica a primeira entrada, seu initramfs e a
presença do outro kernel. Se essas etapas falharem, restaura o drop-in anterior
e mantém o menu ativo. Se houver seleção temporária next_entry pendente, aborta
antes de mudar a preferência.

O backup desta aplicação está em:
`/var/lib/brcmfmac-usb-fix/grub-20261229-192646-PlJx9V`.
Esse diretório privado contém menu e drop-in anteriores e uma cópia do grubenv
quando presente. Os backups não integram a distribuição do projeto.

Para devolver a preferência ao kernel distribuído, mantendo ambos instalados:

```sh
sudo bash /home/guedes/Projetos/brcmfmac-usb-fix/scripts/set-boot-default.sh --stock
```

O rollback do módulo é separado, descrito em [POSTBOOT.md](POSTBOOT.md).
No reboot das 19:34 de 2026-12-29, o kernel e o módulo corrigidos iniciaram
e o Wi-Fi conectou. Para repetir, deixe o GRUB iniciar a opção padrão e
execute check-live.py sem recarregar módulos antes. A evidência desse primeiro
teste está em `evidence/boot-auto-20261229/`.

Esta preferência aponta para o kernel experimental 7.2.11. Não aplica patches
a novas versões nem fornece atualizações de segurança para esse kernel.
A integração upstream e a entrega pela distribuição são o caminho para
abandonar a manutenção desse kernel local.
