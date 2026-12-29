# Resultados da sessão — 2026-12-28

**Atualização em 2026-12-29:** o usuário iniciou o kernel de teste, confirmou
a enumeração USB e instalou a correção isolada WCC. Após recarga, wlan0 ficou
conectada no NetworkManager, com IPv4 e tráfego TX/RX sem erros. O falso
negativo inicial do verificador foi corrigido; a suíte agora tem 36 testes, incluindo o validador GRUB.
O boot automático foi confirmado no reboot das 19:34, com firmware inicializado
em cerca de 4,15 segundos. Boot frio, throughput e suspensão seguem pendentes. Veja [POSTBOOT.md](POSTBOOT.md) e `evidence/live-wifi-20261229/`.
Os resultados abaixo preservam o estado da primeira sessão, anterior ao boot.

| Verificação | Resultado |
|---|---|
| Kernel em execução | 7.2.11-zen1-1-zen, x86_64 |
| GCC | 16.2.1 20260810, igual ao registrado pelo kernel |
| Fonte completa correspondente ao pacote | PKGBUILD coincide com .BUILDINFO; hashes oficiais conferidos; reconstrução Arch idêntica à árvore usada |
| Assinatura do patch ZEN oficial | Validada com o keyring Arch |
| Escopo da alteração na árvore de teste | Somente drivers/usb/core/config.c; opções de hardware preservadas |
| Configuração operacional por sysfs | Capturada; wTotalLength 39, cache útil 38, dois endpoints IN |
| Testes automatizados | 18 aprovados; incluem captura EP0 real e 2.000 entradas aleatórias determinísticas |
| Módulo diagnóstico | Compilado com W=1, sem avisos |
| brcmfmac com patch de diagnóstico | Compilado com W=1, sem avisos; barramentos USB/SDIO/PCIe preservados |
| USB core modificado | config.o compilado com W=1; não é módulo carregável |
| Vermagic dos módulos externos de diagnóstico | 7.2.11-zen1-1-zen SMP preempt mod_unload |
| checkpatch | Zero erros/avisos com --no-signoff --ignore CAMELCASE |
| Hash do módulo original após o trabalho | Igual ao hash anterior |
| srcversion do rebuild externo sem patch versus instalado | Diferente; não é reprodução binária do pacote |
| srcversion do brcmfmac na build completa versus instalado | Igual: 0D110C8324FB67CF2793832 |
| Leitura ampliada EP0 | Executada pelo usuário no host: pedidos 57 e 255 retornam os mesmos 57 bytes |
| Endpoint TX na captura real | Bulk OUT 0x02, pacote 1024, companion completo |
| Carga dos módulos e teste Wi-Fi | Pendentes; sudo bloqueado por no new privileges |
| Dependências da compilação integral | bc, bindgen e rust-src disponibilizados isoladamente com assinaturas verificadas |
| Compilação integral do kernel separado | Concluída, sem erros; release 7.2.11-zen1-bcm43569-test1 |
| Avisos da build completa | Quatro avisos objtool em drivers não modificados; detalhes abaixo |
| Pacote kernel separado | Gerado, aproximadamente 198 MiB, 6.520 módulos; não instalado |
| Auditoria do pacote | Destinos exclusivos, ownership root, inventário de módulos e imagem/vermagic conferidos |
| Teste negativo da auditoria | Destino externo rejeitado; decoder encerrado sem bloqueio |
| Kernel alternativo/boot/rollback funcional | Não executados |
| Publicação GitHub | Preparada; não realizada |

CAMELCASE corresponde aos nomes padronizados dos campos USB existentes no
kernel. Não foi inventado Signed-off-by; o autor humano deve revisar e
certificar o envio. O checkpatch também emite aviso sobre ausência de repositório
Git neste workspace; seu texto automático de prontidão não é validação funcional.

Os testes compilam a função real extraída do patch aplicado e o validador real
do módulo. Exercitam IDs, revisões, velocidades, cabeçalhos, respostas truncadas
e descritores inválidos. Usam tanto a resposta completa real, com TX 0x02,
quanto exemplos explicitamente sintéticos com endereços diferentes para
garantir que o validador não dependa de adivinhar o endereço TX.

A captura do host foi copiada de `/home/guedes/evidence/local-20261228-145916`
para `evidence/ep0-20261228-145916`, com hashes, metadados e análise. O cache
inicial permaneceu idêntico: a leitura de EP0 não reconfigurou o dispositivo.
O erro em `control-capture-attempt.log` é a tentativa anterior feita pela
sessão restrita; não contradiz o sucesso posterior no terminal do host.

O pacote completo está em
`dist/linux-zen-bcm43569-test-7.2.11.zen1.test1-1-x86_64.pkg.tar.zst`.
O relatório `evidence/test-kernel-package-audit.json` confirma 7.761 entradas,
6.520 módulos, ownership root e destinos limitados ao diretório de módulos
do release de teste e à sua licença. O brcmfmac contido tem o srcversion do
original e vermagic `7.2.11-zen1-bcm43569-test1 SMP preempt mod_unload`.

Os quatro avisos objtool foram em qla4xxx, ath11k, f71882fg e
isst_tpmi_core; estão preservados em `evidence/test-kernel-warnings.log`.
Esses arquivos não foram modificados pelo projeto. Não foi determinado se os
avisos já ocorriam na build da distribuição nem se têm efeito em runtime.
Portanto o pacote é experimental, com boot e regressões ainda pendentes.
USB core e brcmfmac não produziram esses avisos.

Logs de compilação e testes estão em `evidence/`. Fonte integral e binários
ficam fora da distribuição Git padrão. Nenhum comando de instalação, depmod,
blacklist, DKMS, substituição de firmware ou carga de módulo foi executado.
