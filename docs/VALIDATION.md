# Validação no host e rollback

**Situação atual, 2026-12-29:** as correções USB e WCC foram validadas após
recarga, com conexão Wi-Fi e tráfego sem erros. A inicialização automática também foi confirmada no reboot das 19:34.
Boot frio, suspensão e benchmark de throughput seguem pendentes. O procedimento atual está em [POSTBOOT.md](POSTBOOT.md);
não é necessário recompilar nem reinstalar para corrigir o verificador.

## Etapa 1: confirmação dos descritores

**Concluída para este adaptador.** A captura de 2026-12-28 às 14:59:16 confirmou
retorno completo de 57 bytes com bulk OUT 0x02. As instruções abaixo permitem
reproduzir a captura; não é necessário repeti-la antes da compilação.

Execute `sudo python3 scripts/capture-usb.py --device 2-3 --control` no host.
O programa confere VID/PID por sysfs e novamente por EP0 para evitar consultar
outro dispositivo se houver renumeração. Não reivindica interfaces, não faz
reset e não envia comandos de firmware. As saídas ficam em
`evidence/local-<data>/`, ignorado pelo Git.

Analise `config-57.bin` e `config-255.bin` com `python3 scripts/analyze-usb.py`.
Condições para prosseguir: resposta completa; três endpoints distintos;
interrupt IN, bulk IN e bulk OUT; companions SuperSpeed completos; pacotes
bulk compatíveis; prefixo igual à captura real. Um exemplo sintético nos testes
nunca deve ser tratado como evidência de hardware.

Alternativamente, `sudo bash scripts/test-diag.sh` consulta 39 e 57 bytes pelo
módulo diagnóstico e registra a classificação no journal. Ele recusa interface
já associada a um driver. Não é necessário remover o brcmfmac original; o
probe original já falhou neste estado. O script remove o módulo diagnóstico
na saída. Se o processo for morto sem executar o trap, use:

```sh
sudo modprobe -r brcmfmac_usb_diag
```

## Etapa 2: módulo brcmfmac isolado, somente diagnóstico

O driver compilado em `build/brcm80211/brcmfmac/brcmfmac.ko` apenas melhora a
mensagem de falha. Não é necessário carregá-lo para confirmar a hipótese por
EP0. Se for testado manualmente, use terminal local e certifique-se de que não
há outra placa usando brcmfmac. Registre `modinfo -n brcmfmac` e o hash antes
de remover temporariamente o módulo com modprobe; carregue a cópia com insmod,
sem copiá-la para `/usr/lib/modules`.

Rollback manual, após remover a cópia de teste:

```sh
sudo modprobe -r brcmfmac
sudo modprobe brcmfmac
sha256sum --check evidence/original-module.sha256
```

Se algum módulo fornecedor estiver mantendo referência ao brcmfmac, interrompa
o teste e investigue os usuários mostrados por `lsmod`; não force a remoção.
Reiniciar também restaura a seleção original, pois não há instalação persistente.

## Etapa 3: candidato USB core

O retorno completo de EP0 foi confirmado. O script fornecido prepara um pacote
de kernel com nome e release próprios, aplicando `patches/0001-*` à fonte
ZEN correspondente e usando a configuração original como base. USB é built-in neste
ambiente; não tente carregar `config.o` nem substituir usbcore durante execução.

**A compilação e a auditoria do pacote já foram concluídas nesta sessão.**
Os comandos de compilação abaixo são para reprodução. O pacote gerado é
`dist/linux-zen-bcm43569-test-7.2.11.zen1.test1-1-x86_64.pkg.tar.zst`, com
6.520 módulos e imagem de boot conferidos. O usuário já instalou e iniciou
esse kernel; as instruções abaixo documentam como reproduzir a instalação.

```sh
cd /home/guedes/Projetos/brcmfmac-usb-fix
sudo pacman -S --needed bc rust-bindgen rust-src
bash scripts/build-test-kernel.sh
```

O script abortou na verificação inicial, pois essas dependências não estavam
disponíveis. Elas foram então obtidas em pacotes oficiais assinados, verificados
com o keyring Arch e extraídos em `build/toolchain/`, dentro do workspace. Não
houve instalação de pacotes no sistema. A build
produz `linux-zen-bcm43569-test` com release `7.2.11-zen1-bcm43569-test1`, sem
substituir `linux-zen`. A diferença de configuração fica registrada em
`evidence/test-kernel-config.diff`. A configuração Rust original é preservada
ou a preparação aborta para investigação da toolchain.

O Rust disponível é 1.101.0; o kernel distribuído havia sido compilado com
1.99.1. O GCC permanece 16.2.1. A diferença de configuração registrada contém
somente os identificadores dessa toolchain e as opções de versão local; as
opções de hardware e Rust foram preservadas.

Depois de uma compilação bem-sucedida, a instalação local do pacote em `dist/`
deve ser realizada no host com pacman. O hook dracut existente no Garuda gera
imagens com o pkgbase separado, `linux-zen-bcm43569-test`. Não carregue esse
kernel antes de confirmar que a imagem e o initramfs foram gerados corretamente
e que existe uma entrada de boot para ele e para um kernel de rollback.

Antes de instalar, o pacote pode ser conferido sem root:

```sh
python3 scripts/audit-test-package.py dist/linux-zen-bcm43569-test-7.2.11.zen1.test1-1-x86_64.pkg.tar.zst
```

O verificador confere os destinos exclusivos do kernel de teste, ownership dos
arquivos, a presença de todos os módulos de modules.order, o release da imagem
e o vermagic/srcversion do brcmfmac. Ele não instala nem carrega módulos.

Neste host `GRUB_DEFAULT=0`, e a instalação de um kernel aciona a atualização
do GRUB. Para manter o kernel distribuído na primeira posição durante o teste,
foi preparado `packaging/grub-test.cfg`, que define apenas GRUB_TOP_LEVEL. O
grub-mkconfig e o script 10_linux instalados neste host suportam essa opção e
o diretório de drop-ins usado abaixo. Depois de conferir o pacote produzido:

```sh
sudo install -Dm644 packaging/grub-test.cfg /etc/default/grub.d/99-brcmfmac-usb-test.cfg
sudo pacman -U dist/linux-zen-bcm43569-test-7.2.11.zen1.test1-1-x86_64.pkg.tar.zst
```

O hook Garuda deve gerar o initramfs e atualizar o menu. Confirme que a transação
terminou sem erros e que existem `/boot/vmlinuz-linux-zen-bcm43569-test` e
`/boot/initramfs-linux-zen-bcm43569-test.img`. A entrada regular de linux-zen
deve continuar na primeira posição. O projeto não executa esses comandos.

Quando estiver pronto para reiniciar, selecione manualmente no GRUB a entrada
`linux-zen-bcm43569-test`, normalmente em opções avançadas. Após o boot:

```sh
uname -r
python3 /home/guedes/Projetos/brcmfmac-usb-fix/scripts/check-live.py
```

O release esperado é `7.2.11-zen1-bcm43569-test1`. O verificador recusa outro
kernel, não altera conexões e não publica SSID, MAC ou IP; registra enumeração,
nome do módulo, estado da interface e contadores TX/RX em `evidence/local-live-*`.
Depois de conectar à rede pelo procedimento habitual, executá-lo novamente
permite registrar carrier, presença de IPv4 e contadores atualizados. Isso
ainda não substitui um teste de tráfego sustentado.

**Observação do ambiente:** o kernel em execução é 7.2.11, mas
`/boot/vmlinuz-linux-zen` já contém 7.3.11. Portanto o boot padrão existente
retorna ao pacote distribuído 7.3.11, e não necessariamente ao kernel 7.2.11
atualmente em memória. A imagem antiga continua em
`/usr/lib/modules/7.2.11-zen1-1-zen/vmlinuz`; não se deve presumir que ela já
tenha uma entrada de boot e initramfs próprios.

O pacote de teste deve ter diretório de módulos, imagem, initramfs e entrada
de boot separados. Mantenha instalado o kernel original e sua entrada de boot.
O script de build não instala esse pacote nem modifica bootloader, initramfs, blacklist
ou DKMS. Rollback consiste em selecionar a entrada original e verificar o
kernel com `uname -r`; remova apenas o pacote de teste depois.

Após voltar ao kernel distribuído, o pacote de teste pode ser removido com
`sudo pacman -R linux-zen-bcm43569-test`. O drop-in criado para preservar a ordem
pode ser removido separadamente; nesse caso regenere o menu com grub-mkconfig.
Nenhum arquivo do pacote original linux-zen deve ser removido nesse processo.

Após inicializar o kernel de teste, valide e registre:

- Enumeração após boot frio e após desconectar/reconectar; cache com três
  endpoints e ausência dos erros de truncamento, companion e TX.
- Interface Wi-Fi criada, firmware operacional identificado e ausência de
  falhas no journal durante associação.
- Associação a uma rede autorizada, DHCP, tráfego TX/RX e reconexão.
- Transferência sustentada em ambas as direções, contadores de erro e teste
  de suspensão/retomada. Velocidade USB 5000 Mbit/s não mede desempenho Wi-Fi.
- Comparação A/B com o kernel original e regressão com outros dispositivos
  brcmfmac disponíveis, incluindo um que não corresponda ao quirk.

Nenhuma dessas verificações funcionais foi executada nesta sessão. Os testes
offline demonstram os limites do matcher e a compilação, não compatibilidade
comprovada no barramento ou estabilidade em uso.
