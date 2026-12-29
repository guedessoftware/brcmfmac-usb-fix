# Preparação para GitHub

A avaliação de integração no kernel oficial, os destinatários atuais e os
rascunhos locais estão em [UPSTREAM.md](UPSTREAM.md). Publicar no GitHub e
submeter ao kernel são etapas diferentes. Nenhum relato foi enviado às listas.

Publique inicialmente como investigação e patch experimental, sem anunciar
validação completa de boot e estabilidade. A conexão Wi-Fi e o carregamento automático após reboot foram confirmados.
Boot frio, suspensão/retomada e tráfego sustentado continuam pendentes. Inclua README, docs, LICENSES, fontes vendor, patches,
scripts, módulo, testes, CI e evidências filtradas. Não inclua a árvore inteira
do Linux, os arquivos baixados, binários de compilação ou capturas locais ainda
não revisadas. Não há firmware redistribuído.

Na sessão inicial o ambiente impedia inicializar `.git`. Em 2026-12-29, após
autorização do proprietário para publicar, o repositório local foi inicializado
na branch main. O repositório público foi criado na mesma data em
https://github.com/guedessoftware/brcmfmac-usb-fix. As capturas locais, árvores de build,
binários e fontes baixados ficam fora do Git; os arquivos rastreados incluem
somente o projeto e evidências selecionadas. O commit usa o endereço noreply
da conta GitHub e não constitui assinatura DCO dos patches.

O pacote de fontes criado por `scripts/package.sh` também pode ser extraído
em outro diretório para executar os testes offline. Relatos às listas do kernel
permanecem rascunhos locais até a revisão e autorização de envio.

O primeiro envio da branch main foi verificado no GitHub. O workflow de testes
offline passou no commit `f7b0dd1f3a35f9d0d5fb1aa6c64a788ce250eee8`:
https://github.com/guedessoftware/brcmfmac-usb-fix/actions/runs/52639537344.

EP0 confirmou a configuração completa de 57 bytes; o boot confirmou a
enumeração corrigida. A segunda correção WCC permitiu conexão e tráfego Wi-Fi
após recarga e carregamento automático no reboot das 19:34. Antes de enviar
upstream, revise os caminhos de erro do candidato WCC e registre regressões
de boot frio, repetição de reboot e suspensão/retomada.
Use `scripts/get_maintainer.pl` da árvore Linux para identificar destinatários
de USB e brcmfmac. Adicione sua própria identidade e Signed-off-by somente após
revisão e concordância com o DCO. Não submeta os exemplos sintéticos como dumps
do hardware. Preserve o SPDX e os avisos de copyright originais.
