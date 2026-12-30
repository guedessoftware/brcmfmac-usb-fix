# Licenças preservadas

Não há uma relicença global dos arquivos do Linux.

| Material | Licença |
|---|---|
| `vendor/brcmfmac-usb.c` e alterações em `patches/0002-*` | ISC, copyright original Broadcom preservado |
| Alterações em `patches/0003-*` e cópia histórica em `patches/hardware-tested/` | ISC, mantendo a licença e o copyright do arquivo original |
| `vendor/usb-core-config.c` e alterações em `patches/0001-*` | GPL-2.0-only, conforme o arquivo original |
| Código novo em `module/`, `scripts/`, `tests/`, `packaging/`, Makefiles, documentação e CI | ISC |
| Árvore completa obtida em `source/` | Licenças originais por arquivo e COPYING do Linux |

Os textos de licença do kernel estão preservados em `LICENSES/`. O valor
`Dual BSD/GPL` de MODULE_LICENSE segue a convenção do brcmfmac original para
identificação pelo carregador; os identificadores SPDX dos fontes continuam ISC.
O firmware não integra esta distribuição; somente seu hash local foi registrado.
