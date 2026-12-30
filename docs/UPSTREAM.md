# Avaliação de contribuição ao Linux oficial

Avaliação em 2026-12-29: há uma falha real e reproduzida no hardware, com uma
correção USB pequena e específica. É viável propor a melhoria aos mantenedores.
A aceitação, a implementação final e o prazo dependem da revisão.
O projeto experimental foi publicado em
https://github.com/guedessoftware/brcmfmac-usb-fix. Os relatos às listas e a
submissão dos patches upstream ainda não foram enviados.

O processo oficial é identificar os responsáveis em MAINTAINERS e enviar os
patches por e-mail, em texto simples, às listas do subsistema. A contribuição
passa por esses mantenedores; não depende de um pedido genérico de homologação
à Linux Foundation. GitHub pode hospedar a reprodução e os testes, mas não
substitui o processo das listas.

## Responsáveis verificados

Extraídos de MAINTAINERS do snapshot atual, com get_maintainer.pl sem
heurísticas de histórico Git:

| Alteração | Mantenedor | Lista principal |
|---|---|---|
| USB core, configuração SuperSpeed | Greg Kroah-Hartman, gregkh@linuxfoundation.org | linux-usb@vger.kernel.org |
| brcmfmac, inicialização USB/WCC | Arend van Spriel, arend.vanspriel@broadcom.com | linux-wireless@vger.kernel.org |

O grupo brcm80211 também lista brcm80211@lists.linux.dev e
brcm80211-dev-list.pdl@broadcom.com. Rechecar destinatários na árvore usada para
o envio. Os assuntos merecem patches separados e coordenação USB/wireless,
pois a primeira falha bloqueia a reprodução da segunda neste adaptador.

## Comparação com o código atual

Foram consultados Makefile e arquivos relevantes da árvore torvalds/linux.
O snapshot é `ec4bfec84a86f7dc056c3d44d7bf27e394e2c2d7`, cujo Makefile indica
7.4.0. Os três fontes e MAINTAINERS foram obtidos pelo conector GitHub, e seus
hashes de objeto Git foram conferidos localmente. Não se compilou nem se
iniciou esse kernel: foi uma revisão dos fontes.

Os patches 0001 e 0003 aplicam nesse snapshot sem fuzz ou ajustes. O usb.c do
brcmfmac é idêntico ao arquivo-base usado no teste ZEN 7.2.11. O USB core ainda
usa wTotalLength para escolher o tamanho da leitura, e o caminho operacional
sem download ainda chama brcmf_attach de forma síncrona. A solicitação do
auxiliar WCC permanece síncrona em fwvid.c. Isso sustenta investigar a correção
no Linux atual; não comprova reprodução nesse kernel nem exclui uma solução
já em outra árvore de mantenedor.

Hashes, comandos e resultados estão em `evidence/upstream-review-20261229.json`.

## Evidência e trabalho restante

| Proposta | Evidência disponível | Próxima etapa |
|---|---|---|
| Ler 57 bytes apesar de wTotalLength 39 | Capturas EP0 de 9, 39, 57 e 255 bytes; mesmos 57 bytes nos dois pedidos maiores; enumeração corrigida no boot | Discutir com USB a representação da exceção e testar na árvore do mantenedor |
| Evitar ciclo brcmfmac/WCC | Falha -512 no boot; solicitação síncrona confirmada no código; candidato permitiu associação, IPv4 e TX/RX após recarga e carregamento automático no reboot | Revisar concorrência e erros e preparar nova revisão |

A exceção USB é limitada a VID/PID, revisão, velocidade e cabeçalho observados.
Os mantenedores podem preferir a infraestrutura de quirks em vez do helper
local. A escolha não altera a evidência dos descritores completos reais.

A revisão WCC v2 já corrige a liberação de recursos se a criação do thread ou
referência de módulo falhar: o chamador usa seu caminho fail existente. O novo
harness compila o callback real e detecta o vazamento da v1 arquivada. A suíte
passou em 47 testes, e o módulo v2 foi compilado, assinado e auditado como 0.2.1.
A instalação continua em 0.2.0, com evidência de reboot; v2 ainda não foi
carregado no hardware. Veja [WCC-V2.md](WCC-V2.md).

Revisar também desconexão concorrente, unload, compilação built-in, os caminhos
assíncronos existentes e o alcance da solução sobre outras identidades.
Não ampliar IDs sem evidência.

O carregamento automático foi confirmado no reboot das 19:34, com firmware
inicializado em cerca de 4,15 segundos. A evidência está em
`evidence/boot-auto-20261229/`. Falta validar boot frio com perda de alimentação
do adaptador, repetir reboot para avaliar consistência, suspensão/retomada e
tráfego sustentado. Testar USB 2 e um brcmfmac não afetado quando houver esse hardware.

## Encaminhamento proposto

1. Validar v2 no hardware e ampliar os testes de regressão. A limpeza de erro
   já foi corrigida e testada; o reboot registrado ainda corresponde à v1.
2. Reproduzir e compilar nas árvores atuais dos mantenedores; verificar se já
   existe correção equivalente nessas árvores.
3. Versionar reprodução, dumps filtrados e testes. Manter GPL-2.0-only no USB
   core e ISC no brcmfmac; não publicar firmware ou dados de rede.
4. Preparar commits separados, explicando defeito, efeito, ambiente, testes e
   limitações. Identificar a origem antes de preencher Fixes. Não inventar
   commit, Tested-by, autoria ou Signed-off-by.
5. O autor humano revisa o código, assume responsabilidade e adiciona sua
   identidade e Signed-off-by conforme o DCO. Conferir também as orientações
   vigentes sobre ferramentas de assistência.
6. Enviar por git send-email aos mantenedores e listas e responder à revisão.
7. Após entrada no mainline, avaliar backport para séries estáveis mantidas e
   acompanhar a entrega pelo Arch/Garuda. A integração upstream não modifica
   sozinha o kernel já instalado: a distribuição precisa entregar a atualização.

Rascunhos locais, não enviados: carta e patches em `docs/upstream/rfc-v2/`,
além dos relatos iniciais `docs/upstream/usb-report.txt` e
`docs/upstream/wcc-report.txt`. Não substituem os commits finais assinados.

## Referências oficiais consultadas

- [Guia de submissão do kernel](https://docs.kernel.org/process/submitting-patches.html)
- [Lista de mantenedores](https://www.kernel.org/doc/html/latest/process/maintainers.html)
- [Processo Linux Wireless](https://wireless.docs.kernel.org/en/latest/en/developers/documentation/submittingpatches.html)
- [Regras de backport stable](https://docs.kernel.org/process/stable-kernel-rules.html)
- [Snapshot consultado](https://github.com/torvalds/linux/tree/ec4bfec84a86f7dc056c3d44d7bf27e394e2c2d7)
