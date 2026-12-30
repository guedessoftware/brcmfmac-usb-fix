# Inicialização completa e carregamento automático

A revisão seguinte está em [WCC-V2.md](WCC-V2.md): v2 / pacote 0.2.1 corrige
a limpeza em falha de criação do thread e passou em 47 testes. O módulo ativo
e as evidências de hardware abaixo continuam sendo v1 / pacote 0.2.0.

## Resultado atual: carregamento automático confirmado após reboot

Em 2026-12-29, o host reiniciou às 19:34:15 com o kernel corrigido como padrão.
O journal desse novo boot registra o driver e a inicialização do firmware em
cerca de 4,15 segundos. O módulo ativo tem srcversion
`22040D130FD68DE79F7EBEC`; wlan0 aparece conectada no NetworkManager, com IPv4.
O relatório das 19:37:55 mostra 2.084 pacotes TX, 4.746 RX e zero erros nos
contadores TX/RX. Não há falha de carregamento WCC no log acessível desse boot.
As evidências filtradas estão em `evidence/boot-auto-20261229/`.

A captura do verificador traz `boot_vendor_load_errors: null`; isoladamente
esse valor não distingue ausência de correspondências e indisponibilidade do
journal. A confirmação adicional acima foi feita lendo o journal diretamente.
Os avisos sobre clm_blob e txcap_blob ausentes e o taint de módulo externo
foram preservados na evidência. A conexão foi estabelecida apesar desses
avisos. Isso não comprova disponibilidade de todos os canais ou funcionalidades.

Esse reboot valida a inicialização automática observada. Não foi confirmado
um ciclo de perda de alimentação do adaptador; boot frio, suspensão/retomada
e benchmark de throughput permanecem pendentes.

## Resultado anterior: conexão confirmada após recarga

Em 2026-12-29 às 19:01, o usuário instalou o pacote 0.2.0-1 e o script
recarregou o módulo. A verificação posterior confirmou wlan0 conectada pelo
NetworkManager, carrier 1, endereço IPv4 global, 109 pacotes TX e 651 RX,
sem erros nos dois sentidos. O módulo ativo tem srcversion
`22040D130FD68DE79F7EBEC`.

O primeiro relatório deu um falso negativo: o brcmfmac USB registra o netdev
sob o dispositivo USB 2-3, mas o vínculo driver/module está na interface
filha 2-3:1.0. O verificador agora considera esse vínculo quando é inequívoco,
e termina com código 0, `radio_initialized: true` e
`initialization_status: network-interface-ready`. Cinco testes de regressão
cobrem esse layout, o vínculo direto, desconexão, outro adaptador e ambiguidade.
Naquela verificação, a suíte tinha 30 testes aprovados. Depois foram
adicionados seis testes do validador GRUB, totalizando 36.

Os registros -512 em `boot_vendor_load_errors` são históricos de todo o boot;
eles podem anteceder a recarga bem-sucedida do módulo. Não invalidam uma
interface atualmente conectada. Evidências filtradas, sem SSID ou endereços,
estão em `evidence/live-wifi-20261229/`.

Não é necessário reinstalar para corrigir o relatório. Para conferir agora:

```sh
python3 /home/guedes/Projetos/brcmfmac-usb-fix/scripts/check-live.py
```

A etapa seguinte foi o reboot das 19:34, validado acima. Para repetir esse
teste, inicie `7.2.11-zen1-bcm43569-test1` e execute o mesmo verificador sem
recarregar módulos antes. Boot frio, suspensão/retomada e benchmark de
throughput permanecem pendentes.
A interface já está conectada nesta sessão; não foi interrompida pelo agente.
O usuário também definiu o kernel corrigido como padrão no GRUB; configuração
e reversão estão em [BOOT-DEFAULT.md](BOOT-DEFAULT.md).

As mensagens dracut sobre cifs e nfs vieram da imagem fallback que omite
network, do qual esses módulos de montagem remota dependem. A execução seguiu
até a carga e conexão do Wi-Fi; essas mensagens não indicam falha no brcmfmac.
O script agora omite também cifs e nfs nessa imagem de boot local. Os initramfs
existentes não foram regenerados pelo agente nesta verificação.

## Falha observada no primeiro boot

Em 2026-12-29, o kernel `7.2.11-zen1-bcm43569-test1` iniciou no hardware real.
A correção USB funcionou: o cache agora contém os 57 bytes completos, os três
endpoints e todos os companions. Porém nenhuma interface Wi-Fi foi criada.

O journal mostra a segunda falha em cerca de 197 segundos de boot:

```text
brcmf_fwvid_request_module: mod=wcc: failed -512
brcmf_attach: brcmf_fwvid_attach failed
probe with driver brcmfmac failed with error -512
```

O módulo `brcmfmac_wcc` existe, está assinado e acaba ficando carregado. Não é
o arquivo de firmware ausente. No boot observado, o dispositivo já estava na
personalidade operacional `0a5c:0bdc`, com o firmware mantido através do reboot.
Esse caminho chama brcmf_attach durante module_init do brcmfmac; brcmf_attach
carrega WCC de forma síncrona, e WCC depende do brcmfmac ainda em inicialização.
O carregamento fica preso até a interrupção da tarefa, deixando o USB sem driver.

## Retomada imediata com o módulo já carregado

```sh
sudo bash /home/guedes/Projetos/brcmfmac-usb-fix/scripts/reprobe-bcm43569.sh
```

Essa opção confirma identidade, revisão, kernel e estado dos módulos e associa
somente a interface USB 2-3:1.0. Não instala arquivos nem muda o boot. É um teste
de retomada; não é a correção do carregamento automático no próximo boot.

## Atualização isolada do módulo no kernel de teste

O patch `0003-brcmfmac-bcm43569-postboot-init.patch` adia somente a inicialização
da identidade `0a5c:0bdc`, revisão 0001, enquanto o módulo principal está COMING.
Um kthread curto permite que module_init termine antes da solicitação de WCC.
Não altera a detecção dos outros IDs, o caminho de download do firmware nem a
compilação built-in. O thread mantém referências de módulo e dispositivo, usa
a completion já existente para desconexão e sai por module_put_and_kthread_exit.
Não acessa devinfo depois de sinalizar a completion.

Não foi usado PROBE_PREFER_ASYNCHRONOUS: request_module síncrono em workers
genéricos async é explicitamente advertido pelo kernel. O contexto normal do
kthread evita esse problema.

O módulo foi compilado com W=1 e assinado com a mesma chave do kernel de teste.
Os 25 testes passaram, incluindo falha ao iniciar o thread, falha de alocação,
falha de attach e desconexão que torna devinfo inacessível imediatamente após
a completion. A carga real e a conexão após recarga foram confirmadas;
a inicialização automática também foi confirmada no reboot das 19:34.

O pacote pronto tem cerca de 347 KiB:
`dist/brcmfmac-bcm43569-test1-0.2.0-1-x86_64.pkg.tar.zst`.
Ele depende da versão exata do kernel de teste e contém apenas o módulo em
`/usr/lib/modules/7.2.11-zen1-bcm43569-test1/updates/brcmfmac.ko.zst` e sua licença.
O módulo-base em `kernel/` e o kernel distribuído linux-zen são preservados.

Para instalar e preparar o carregamento automático:

```sh
sudo bash /home/guedes/Projetos/brcmfmac-usb-fix/scripts/enable-postboot-fix.sh
```

O script instala o pacote, gera os índices de módulos e reconstrói somente os
initramfs do kernel de teste, incluindo brcmfmac e WCC. Se não houver interface
brcmfmac em uso e nenhum outro módulo depender do driver, ele recarrega o módulo
para testar agora e executa check-live.py. Se já houver interface brcmfmac,
preserva a conexão; o módulo novo será validado no próximo boot. A instalação
foi executada pelo usuário; o agente fez somente verificações de leitura
após essa instalação.

Não é necessário compilar outro kernel. Para reproduzir o módulo e o pacote:

```sh
bash scripts/build-postboot-module.sh
```

## Rollback

```sh
sudo bash /home/guedes/Projetos/brcmfmac-usb-fix/scripts/enable-postboot-fix.sh --rollback
```

Isso remove o override e recompõe os initramfs do kernel de teste com o driver
base. O módulo já carregado em memória só é substituído após recarga ou reboot.
Também é possível iniciar o linux-zen distribuído, que não recebe esse override.

## Evidências

Os logs e o cache do boot real estão em `evidence/boot-test1-20261229/`.
A compilação, os testes e a auditoria do pacote estão em
`evidence/postboot-module-build.log`, `evidence/postboot-tests.log` e
`evidence/postboot-package-audit.json`. O srcversion do módulo novo é
`22040D130FD68DE79F7EBEC`; o original permanece `0D110C8324FB67CF2793832`.

O módulo-base instalado no kernel de teste foi comparado byte a byte com o
pacote de 28/12 e permanece idêntico. O resultado está em
`evidence/boot-test1-20261229/base-module-integrity.json`. O diretório da antiga
distribuição `7.2.11-zen1-1-zen` já não está presente nesta sessão; por isso
`evidence/original-module.sha256` é apenas um registro histórico da primeira
sessão, não uma verificação reaplicável ao sistema atual. O rollback atual usa
o módulo-base preservado do kernel de teste ou o linux-zen distribuído instalado.

O sucesso final exige `radio_initialized: true`, uma interface gerenciada pelo
NetworkManager, associação, DHCP e TX/RX. `enumeration_ok: true` isoladamente
confirma apenas a parte USB. A inicialização automática foi confirmada em um reboot. Ainda faltam os
ensaios de boot frio, suspensão/retomada e throughput sustentado.
