# OpenPost — guia rápido em português

O OpenPost é uma ferramenta local e de código aberto para preparar mídia antes da edição. Não envia arquivos para a internet e não altera nem apaga a mídia original.

## Começar no Mac

1. Instale Python 3.10 ou mais recente e o FFmpeg. Se você já usa Homebrew, pode executar `brew install python ffmpeg`.
2. Extraia o pacote do projeto. Abra o Terminal na pasta que contém `pyproject.toml`.
3. Execute `python3 -m openpost gui`.

Se o Python não tiver Tkinter, use a versão do Python com Tk instalado ou execute a interface de linha de comando: `python3 -m openpost --help`.

### Media inventory — inventário

Selecione uma pasta de mídia e um novo arquivo CSV ou JSON. O relatório mostra os arquivos encontrados, os metadados (quando habilitados) e os grupos de cópias idênticas. Não remove duplicatas.

### Proxies

Selecione a pasta original e uma pasta de saída separada. Escolha ProRes Proxy (recomendado para o fluxo editorial inicial) ou H.264 e a altura máxima. A ferramenta mantém a estrutura das subpastas e ignora os proxies já existentes.

### Project folders — estrutura

Escolha uma pasta de projeto. O OpenPost cria pastas para footage, áudio, proxies, arquivos de projeto, gráficos, exports e documentos.

## Exemplo

```sh
python3 -m openpost init ~/Movies/MeuProjeto
python3 -m openpost scan ~/Movies/MeuProjeto/01_Footage --metadata -o ~/Movies/MeuProjeto/07_Documents/inventario.csv
python3 -m openpost proxy ~/Movies/MeuProjeto/01_Footage ~/Movies/MeuProjeto/03_Proxies --preset prores --height 720
```

O projeto está na versão inicial. Os proxies são arquivos para vinculação manual no Premiere ou DaVinci; ainda não há integração direta com os programas. Teste com suas mídias antes de usar em produção, principalmente arquivos HDR, RAW, anamórficos, VFR ou com áudio multicanal. A documentação completa em inglês está em [README.md](README.md).
