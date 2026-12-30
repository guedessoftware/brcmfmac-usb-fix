# Revisão v2 do candidato WCC

A versão 0.2.0 criou a interface Wi-Fi após recarga e no reboot documentado.
O módulo ativo continua sendo essa versão. Sua evidência de hardware está em
`evidence/boot-auto-20261229/`, com srcversion `22040D130FD68DE79F7EBEC`.

Na revisão, foi confirmado que o retorno direto de brcmf_usb_defer_postboot
pulava o rótulo fail se a referência de módulo ou a criação do thread falhasse.
O chamador já havia alocado o barramento e os recursos USB. O helper liberava
suas referências, mas não esses recursos do chamador.

O patch 0003 atual guarda o resultado em ret e usa goto fail em caso de erro.
O sucesso continua retornando zero e deixando a inicialização para o thread.
O patch v1 foi preservado, sem alteração, em `patches/hardware-tested/`.

## Verificação realizada

A suíte agora tem 47 testes. O novo harness compila o bloco de helpers e o
callback real brcmf_usb_probe_cb extraídos do patch aplicado. Injeta falhas de
thread e referência de módulo e verifica retorno, liberação de barramento,
recursos USB e referências, e a ordem da limpeza existente. O mesmo harness
detecta o vazamento ao aplicar o patch v1 arquivado, demonstrando que o teste
falharia sem a correção.

Os caminhos de sucesso diferido, módulo já live, outro ID USB, download de
firmware e erros síncronos também são exercitados. Há compilações do harness
com o ramo de módulo habilitado e desabilitado. Isso não equivale a uma build
completa do kernel com brcmfmac built-in, nem testa locks reais ou hardware.

O módulo v2 foi compilado com W=1, assinado com a chave do kernel de teste e
empacotado separadamente como 0.2.1-1. A auditoria conferiu dois arquivos de
payload, ownership root, dependência do kernel exato, vermagic e certificado.
O checkpatch retornou zero erros e avisos. Esse resultado verifica estilo,
não declara prontidão funcional ou aceitação upstream.

| Versão | Estado | srcversion |
|---|---|---|
| 0.2.0 / v1 | Instalado e ativo; conexão após recarga e reboot confirmadas | `22040D130FD68DE79F7EBEC` |
| 0.2.1 / v2 | Compilado, assinado, empacotado e auditado; hardware pendente | `4F219B17601CA61BD5E05DC` |

Logs e resultados: `evidence/wcc-v2-tests.log`, `wcc-v2-module-build.log`,
`wcc-v2-package-audit.json`, `wcc-v2-module.sha256` e `wcc-v2-checkpatch.log`.
Os binários e a chave privada ficam fora do Git. A versão nova não foi
instalada ou carregada pelo agente.

## Reproduzir e testar o candidato

```sh
make test
bash scripts/build-postboot-module.sh --candidate
```

Isso usa `build/postboot-review/` e gera
`dist/brcmfmac-bcm43569-test1-0.2.1-1-x86_64.pkg.tar.zst`. O comando sem opção
(ou --tested) reproduz a versão v1 em `build/postboot/` e mantém o pacote 0.2.0.

Para instalar explicitamente o candidato no kernel de teste:

```sh
sudo bash /home/guedes/Projetos/brcmfmac-usb-fix/scripts/enable-postboot-fix.sh --candidate
```

O script prepara os initramfs do kernel de teste. Se houver interface brcmfmac
ativa, preserva a conexão e deixa a versão nova para o próximo boot. Nesse
caso, o verificador executado logo após a instalação ainda mostra o módulo v1
em memória; isso não valida v2. Após reboot, confirme o srcversion v2 acima e
`radio_initialized: true`, sem recarga manual.

Para voltar ao pacote v1 que já passou no hardware, execute o mesmo script
sem --candidate, usando o pacote 0.2.0 preservado em dist, e reinicie. A opção
--rollback remove o override e devolve o módulo-base; é uma reversão diferente,
que também retira a correção WCC. O kernel distribuído continua disponível.

## Revisão de concorrência e alcance

O worker preserva referências ao módulo e dispositivo, e não acessa devinfo
depois de completar dev_init_done. O harness de ciclo de vida torna devinfo
inacessível imediatamente após essa completion. O barramento USB usa
need_parent_lock=true, e a liberação do driver no erro segue o padrão do
callback de firmware já existente. Essas observações orientam a revisão;
não substituem testes reais de desconexão/unload concorrente.

O match continua baseado no ID operacional e revisão observados, e não numa
identificação exclusiva do chip por registrador. A adequação desse escopo e a
possibilidade de uma solução genérica para a dependência WCC precisam ser
avaliadas pelos mantenedores. Não foram ampliados IDs nem alterado o firmware.

## Rascunhos para os mantenedores

`docs/upstream/rfc-v2/` contém carta de apresentação e dois patches RFC, um
para USB core e outro para brcmfmac. Eles aplicam sem fuzz ao snapshot mainline
registrado. Os campos de autor são placeholders, e não há Signed-off-by.

Antes do envio: validar o candidato v2 no hardware, conferir as árvores dos
mantenedores, revisar o código, preencher a identidade pública do autor e seu
DCO. Não houve envio de e-mails ou submissão upstream nesta revisão.
