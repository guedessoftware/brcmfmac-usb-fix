# BCM43569 USB configuration investigation

[English summary and review status](README.en.md) · [Como contribuir](CONTRIBUTING.md)

[![Offline tests](https://github.com/guedessoftware/brcmfmac-usb-fix/actions/workflows/tests.yml/badge.svg)](https://github.com/guedessoftware/brcmfmac-usb-fix/actions/workflows/tests.yml)

Correção **experimental**, ferramentas de diagnóstico e evidências para Broadcom
BCM43569/2 no Garuda Linux, kernel `7.2.11-zen1-1-zen`.

**Estado: correção USB e WCC v1 confirmados no hardware, incluindo carregamento
automático após reboot no kernel definido como padrão. O NetworkManager mostra
wlan0 conectada, com IPv4 e tráfego TX/RX sem erros. Boot frio, suspensão e
benchmark de throughput ainda não foram validados.**
O módulo-base do kernel de teste foi conferido contra o pacote original e está
intacto. A atualização isolada usa apenas `updates/`
do kernel de teste. Veja [o procedimento atual](docs/POSTBOOT.md).

A revisão WCC v2 corrige a limpeza de recursos se a criação do thread falhar.
Ela passou em 47 testes e foi compilada separadamente como 0.2.1; o módulo ativo
permanece 0.2.0, já validado no reboot. A v2 ainda precisa de validação em
hardware e revisão de concorrência. Veja [WCC-V2.md](docs/WCC-V2.md).

Para aplicar a atualização de aproximadamente 347 KiB e preparar o boot automático:

```sh
sudo bash /home/guedes/Projetos/brcmfmac-usb-fix/scripts/enable-postboot-fix.sh
```

O hardware muda de `0a5c:bd27` para `0a5c:0bdc` depois do download do firmware.
Na personalidade operacional, anuncia três endpoints e `wTotalLength=39`, mas o
cache do kernel contém somente interrupt IN `0x81` e bulk IN `0x82`. Falta bulk
OUT. Os logs mostram um byte excedente descartado e o companion do segundo
endpoint ausente. O sysfs exporta 38 bytes da configuração, além dos 18 bytes do
descritor do dispositivo.

Uma captura EP0 executada no host confirmou que o hardware fornece **57 bytes**,
mesmo anunciando 39. O comprimento anunciado coincide com o layout USB 2 sem
companions: `9 + 9 + 3×7 = 39`, enquanto `9 + 9 + 3×(7+6) = 57`.
Pedidos de 57 e 255 bytes retornaram exatamente a mesma configuração completa,
incluindo **Bulk OUT `0x02`**. O pedido de 39 bytes termina no primeiro byte
do segundo companion. Os bytes reais estão em `evidence/ep0-20261228-145916/`.

## Conteúdo

| Arquivo | Finalidade |
|---|---|
| `patches/0001-*` | Candidato USB core: pedir 57 bytes somente para o ID, revisão, velocidade e cabeçalho observados |
| `patches/0002-*` | Mensagem de diagnóstico no brcmfmac; isoladamente não corrige a enumeração |
| `patches/0003-*` | Inicialização postboot do BCM43569 sem ciclo no carregamento de WCC |
| `module/` | Módulo opcional que lê descritores por EP0, sem substituir brcmfmac |
| `scripts/capture-usb.py` | Captura do cache e, com `--control`, respostas reais para pedidos de 9, 39, 57 e 255 bytes |
| `scripts/analyze-usb.py` | Análise dos descritores capturados |
| `scripts/build-test-kernel.sh` | Compilação e empacotamento de um kernel separado, sem instalação |
| `scripts/check-live.py` | Verificação de enumeração e interface após iniciar o kernel de teste |
| `scripts/audit-test-package.py` | Conferência de destinos, módulos e imagem do pacote, sem instalar |
| `scripts/enable-postboot-fix.sh` | Instalação/rollback do módulo corretivo apenas no kernel de teste |
| `packaging/PKGBUILD` | Pacote linux-zen-bcm43569-test, coexistente com linux-zen |
| `tests/` | Testes C/Python, incluindo exclusão de outros dispositivos |
| `evidence/` | Captura real, logs, hashes e resultados desta sessão |
| `vendor/` | Arquivos originais usados para aplicação e testes dos patches |

## Reprodução

Requisitos locais: Python 3.9+, GCC, make, patch, Perl, curl, tar e headers do
kernel escolhido. `rg` é utilizado pelo script de compilação.

```sh
make test module
bash scripts/fetch-source.sh
bash scripts/build-kernel-parts.sh
```

`fetch-source.sh` obtém a árvore completa ZEN `v7.2.11-zen1`, verifica o hash
registrado e compara os dois arquivos relevantes com `vendor/`. O arquivo e a
árvore completa já foram obtidos nesta sessão em `downloads/` e `source/`.
Também foram verificados o PKGBUILD histórico, os hashes oficiais e a assinatura
do patch ZEN; a reconstrução pela receita Arch coincide com a árvore utilizada.
A fonte original não é alterada; somente cópias em `build/` recebem os patches.
Os headers são selecionados por `/usr/lib/modules/$(uname -r)/build`, pois o
pacman já registra `7.3.11.zen1-2`, diferente do kernel em execução.

Artefatos locais:

- `build/diag/brcmfmac_usb_diag.ko`: diagnóstico opcional por EP0.
- `build/brcm80211/brcmfmac/brcmfmac.ko`: driver original com diagnóstico adicional.
- `build/core/config.o`: objeto USB core com o candidato de correção.

O kernel atual tem `CONFIG_USB=y`: **a correção de leitura no USB core não pode
ser aplicada trocando apenas brcmfmac.ko**. O objeto `config.o` verifica a
compilação, mas não é um módulo carregável. Consulte [validação e rollback](docs/VALIDATION.md)
antes de qualquer teste de um kernel alternativo.

## Captura confirmada no host

Execute no terminal do próprio Garuda, com o adaptador na personalidade
operacional e sem driver associado:

```sh
sudo python3 scripts/capture-usb.py --device 2-3 --control
sudo bash scripts/test-diag.sh
```

As alternativas fazem leituras padrão GET_DESCRIPTOR; não fazem reset, download
de firmware ou alteração de configuração. O segundo comando carrega apenas o
módulo diagnóstico e o remove automaticamente ao terminar. A falha de probe
`-ENODEV` desse módulo é intencional: ele deixa a interface livre.

O primeiro comando já foi executado no host e sua captura foi incorporada aos
18 testes de descritores. A suíte atual tem 47 testes, incluindo o callback completo do probe, o ciclo
de vida do worker, o verificador de interfaces e o validador GRUB. O módulo diagnóstico é opcional. O kernel com a correção USB já
foi iniciado e validado nessa etapa; a atualização WCC também foi carregada e a conexão Wi-Fi confirmada, conforme
[POSTBOOT.md](docs/POSTBOOT.md).

Na primeira sessão, `/dev/bus/usb` não estava acessível e sudo estava impedido por
`no new privileges`. A captura EP0 foi fornecida pelo usuário, executada no
terminal do host. Não houve carga de módulo, teste de tráfego nem troca do driver.
Essa descrição registra a sessão de 2026-12-28. No boot de 2026-12-29, a
enumeração foi validada, e a segunda falha está documentada em
[POSTBOOT.md](docs/POSTBOOT.md). Os resultados históricos estão registrados em
[RESULTS.md](docs/RESULTS.md).

## Preparar o próximo teste

O pacote já foi produzido nesta sessão, com aproximadamente 198 MiB:
`dist/linux-zen-bcm43569-test-7.2.11.zen1.test1-1-x86_64.pkg.tar.zst`.
A auditoria conferiu os destinos exclusivos, os 6.520 módulos de modules.order
e a correspondência da imagem com o vermagic do brcmfmac. Ele foi instalado e
iniciado pelo usuário em 2026-12-29; a primeira correção funcionou no hardware.
O procedimento de instalação, escolha manual no GRUB e rollback está em
[VALIDATION.md](docs/VALIDATION.md). Para reproduzir a compilação em outra cópia:

A verificação inicial identificou `bc`, `bindgen` e os fontes da biblioteca
Rust ausentes. Nesta sessão, esses componentes foram obtidos em pacotes oficiais
Arch, tiveram suas assinaturas verificadas com o keyring Arch e foram extraídos
em `build/toolchain/`, sem instalação no sistema. O script encontra essa cópia
local automaticamente. Em uma cópia nova do projeto, as dependências podem ser
disponibilizadas normalmente antes da compilação:

```sh
sudo pacman -S --needed bc rust-bindgen rust-src
bash scripts/build-test-kernel.sh
```

O script usa a configuração do kernel em execução e uma cópia isolada da fonte,
mantém Rust habilitado quando presente na configuração original e gera o release
`7.2.11-zen1-bcm43569-test1`. A compilação integral pode ser demorada; usa quatro
jobs por padrão, ajustáveis por `JOBS`. Ao terminar, o pacote coexistente estará
em `dist/`. **O script não executa pacman, não instala o pacote e não altera boot.**
A build completa teve quatro avisos objtool em drivers não modificados;
os detalhes estão em [RESULTS.md](docs/RESULTS.md).
O boot e a enumeração USB foram testados, assim como a conexão após recarga
do módulo. O kernel corrigido foi definido como padrão do GRUB pelo usuário;
a inicialização automática foi confirmada no reboot das 19:34 de 2026-12-29. Veja
[POSTBOOT.md](docs/POSTBOOT.md) e [preferência e reversão do boot](docs/BOOT-DEFAULT.md).

## Preferência de inicialização

O kernel corrigido já foi definido como padrão neste host em 2026-12-29.
O script `scripts/set-boot-default.sh` faz backup e valida o novo menu antes
de substituí-lo; `--stock` devolve a preferência ao linux-zen distribuído.
Não reinstala o GRUB nem remove kernels. Veja [BOOT-DEFAULT.md](docs/BOOT-DEFAULT.md).

## Publicação e licença

Preservadas as licenças por arquivo: **ISC** para brcmfmac e ferramentas novas;
**GPL-2.0-only** para USB core. Veja [LICENSE.md](LICENSE.md).
Firmware proprietário não é redistribuído. O projeto contém CI offline e
[instruções de publicação](docs/PUBLISHING.md). A [avaliação upstream](docs/UPSTREAM.md) identifica
mantenedores USB/wireless, verifica os fontes atuais e registra o trabalho
restante antes do envio. Os rascunhos de relatos permanecem locais.

Referências primárias: [release ZEN](https://github.com/zen-kernel/zen-kernel/releases/tag/v7.2.11-zen1),
[fonte USB core](https://github.com/zen-kernel/zen-kernel/blob/v7.2.11-zen1/drivers/usb/core/config.c),
[fonte brcmfmac](https://github.com/zen-kernel/zen-kernel/blob/v7.2.11-zen1/drivers/net/wireless/broadcom/brcm80211/brcmfmac/usb.c).
