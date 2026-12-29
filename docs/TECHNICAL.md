# Diagnóstico técnico

## Evidência observada

A captura real está em `tests/fixtures/0a5c-0bdc-super-cached.hex` e
`evidence/descriptors-cached.bin`. É uma leitura de cache sysfs, não de EP0.
O dispositivo operacional informa `bcdDevice=0001`, USB 3.0, 5000 Mbit/s,
configuração 1 e interface 0, classe/subclasse/protocolo `ff/02/ff`.

| Offset na configuração | Tamanho | Conteúdo |
|---|---:|---|
| 0 | 9 | Configuração; `wTotalLength=0x0027` (39) |
| 9 | 9 | Interface; `bNumEndpoints=3` |
| 18 | 7 | Interrupt IN `0x81`, pacote 64 |
| 25 | 6 | Companion SuperSpeed do interrupt |
| 31 | 7 | Bulk IN `0x82`, pacote 1024 |
| 38 | 6 | Companion bulk IN; ausente do cache sysfs, presente em EP0 |
| 44 | 7 | Bulk OUT `0x02`, pacote 1024; presente em EP0 |
| 51 | 6 | Companion bulk OUT; presente em EP0 |

O log registra `config 1 descriptor has 1 excess byte, ignoring`.
Em `usb_parse_configuration()`, o primeiro percurso descarta o byte que não
forma um cabeçalho completo e normaliza `config->desc.wTotalLength` para 38.
O cabeçalho raw mantém o valor original 39. O atributo sysfs `descriptors` usa
o tamanho normalizado para exportar o buffer raw. Portanto os 56 bytes do
arquivo são `18 + 38`, sem contradição com o pedido original de 39 bytes.
A captura posterior por EP0 mostrou que o byte descartado é `0x06`, o tamanho
do segundo companion: sozinho ele não constitui um cabeçalho de descritor.
Os companions bulk reais indicam `bMaxBurst=1` e não usam streams. Esses valores
permanecem nos descritores reais entregues ao parser; não são sintetizados.

## Relação entre os três erros

1. `usb_submit_urb failed -19`: `-ENODEV`; no log sucede a desconexão do
   dispositivo de download e antecede a enumeração operacional. A interpretação
   sustentada pela sequência é uma tentativa DL_GETVER no dispositivo antigo
   durante a transição. Isso não demonstra, por si só, firmware ausente ou
   funcionamento correto do firmware após a transição.
2. `invalid SuperSpeed endpoint companion descriptor ... length 0`: a análise
   só recebeu bytes até o fim do segundo endpoint; não há companion disponível.
3. `No TX (out) Bulk EP found`: `brcmf_usb_probe()` percorre endpoints já
   analisados pelo USB core. Há somente os dois endpoints IN no cache.

O firmware instalado é reconhecido e o log identifica BCM43569/2. Os IDs de
download e operacional já estão na tabela do driver. Acrescentar IDs, instalar
novamente o mesmo firmware ou escolher arbitrariamente um número de TX não
resolve a ausência do endpoint nas estruturas do USB core e no contexto xHCI.

## Causa confirmada por EP0

A causa demonstrada é o comprimento incorreto no descritor operacional: o
firmware anuncia 39 bytes, mas fornece uma configuração de 57 bytes com três
endpoints SuperSpeed completos. Isso leva o USB core a pedir apenas o prefixo
de 39 bytes, truncando o segundo companion e omitindo o endpoint TX inteiro.
O valor 39 corresponde exatamente à configuração sem companions; 57 inclui
os três companions. Não há acesso ao fonte interno do firmware para identificar
a rotina que produz o valor incorreto.

Em 2026-12-28 às 14:59:16, o usuário executou `capture-usb.py --control` no
host. Os resultados preservados em `evidence/ep0-20261228-145916/` são:

| Pedido GET_DESCRIPTOR | Resposta | Resultado |
|---:|---:|---|
| 9 | 9 | Cabeçalho anuncia wTotalLength=39 |
| 39 | 39 | Primeiro byte do segundo companion no final |
| 57 | 57 | Configuração completa, incluindo bulk OUT 0x02 |
| 255 | 57 | Mesmos 57 bytes, confirmando o fim da configuração |

As duas respostas completas são idênticas, preservam o cabeçalho incorreto e
passam pelo validador C compartilhado com o módulo diagnóstico. Os 39 bytes da
resposta curta são exatamente o prefixo da resposta completa. Isso confirma
que ampliar a leitura recupera os descritores ausentes, mas enumeração com
USB core corrigido, associação e tráfego Wi-Fi ainda precisam ser testados.

O candidato altera o comprimento do pedido antes do cache e da análise:
somente `0a5c:0bdc`, revisão USB `0001`, exatamente USB_SPEED_SUPER,
uma configuração, índice zero, cabeçalho completo `09 02 27 00 01 01 00 a0 70`
e comprimento calculado 39. Solicita 57 bytes e mantém o tratamento normal de
retornos curtos e a análise do USB core. A revisão do chipset `/2` consta do
log de boot; não deve ser confundida com `bcdDevice`. O bootloader `bd27`,
Cypress `04b4:0bdc`, outras revisões, velocidades e cabeçalhos não são alterados.

O quirk não modifica o cabeçalho fornecido pelo firmware: o campo raw
wTotalLength continuará com 39. O critério de validação é o cache do kernel
conter os 57 bytes completos, incluindo o terceiro endpoint, e a interface
funcionar. O parser normaliza o comprimento da configuração analisada para 57.

Não se copiam descritores sintéticos para o kernel, não se mudam estruturas
compartilhadas de interfaces durante probe e não se ignora a validação de
endpoints. Isso mantém a configuração do HCD no caminho normal do USB core.

O quirk existente `USB_QUIRK_WINDOWS_CONFIG_REQ_SIZE` não basta nesta árvore:
mesmo que o primeiro pedido de 255 bytes retorne todos os bytes, o código copia
somente `wTotalLength` antes de analisar. Essa constatação vem de
`usb_get_configuration()` da versão obtida, não de uma tentativa no hardware.

## Proveniência

Fonte completa: tag ZEN `v7.2.11-zen1`, arquivo codeload com SHA-256 registrado
em `evidence/source-archive.sha256`. Os arquivos relevantes conferem byte a
byte com `vendor/`. O Makefile informa 7.2.11 e EXTRAVERSION=-zen1.
Headers, Module.symvers e configuração são os instalados para o kernel em
execução, não o link `/usr/src/linux-zen` para a versão mais nova.
O PKGBUILD histórico `7.2.11.zen1-1` foi recuperado do repositório oficial Arch;
seu SHA-256 coincide exatamente com o campo pkgbuild_sha256sum do .BUILDINFO
do pacote original em cache. Ele usa Linux 7.2.11 mais o patch ZEN oficial,
sem patches adicionais de driver. O tarball Linux e o patch ZEN foram obtidos
e conferidos contra os hashes da receita. A assinatura do patch ZEN foi
validada com a chave de Jan Alexander Steffens presente no keyring Arch.
A configuração config.x86_64 também coincide com o BLAKE2b registrado na receita.

Reconstruindo a árvore com o tarball Linux e o patch oficial, a comparação
recursiva de conteúdo com a árvore codeload não encontrou nenhuma diferença.
As evidências estão em `evidence/arch-packaging/`. A fonte reconstruída está em
`source/arch-package/linux-7.2.11`, antes de acrescentar os arquivos de versão
local criados pelo empacotamento. Isso confirma a correspondência dos fontes
com a receita do pacote original; a build de teste usa uma versão local própria.

Também foi recompilado o driver sem o patch: seu `srcversion` difere do módulo
instalado (`evidence/source-comparison.json`). A comparação não comprova
equivalência com o binário distribuído. Compilações externas usam listas de
dependências e caminhos diferentes. A verificação posterior da receita e da
árvore completa confirma a correspondência dos fontes, mas não transforma o
rebuild externo em uma reprodução binária do pacote distribuído.

Na compilação completa posterior, o brcmfmac sem alterações, construído dentro
da árvore do kernel de teste, produziu `srcversion=0D110C8324FB67CF2793832`,
exatamente igual ao módulo original. A diferença anterior do rebuild externo
não se reproduziu na build completa. A alteração funcional continua restrita
ao USB core; o driver brcmfmac usado nesse kernel é o original.

Referência para `-ENODEV`: [documentação USB do Linux](https://docs.kernel.org/driver-api/usb/error-codes.html).
