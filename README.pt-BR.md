# OpenPost — guia rápido em português

O OpenPost é uma ferramenta local e de código aberto para preparar mídia antes da edição. Não envia arquivos para a internet e não altera nem apaga a mídia original.

## Novidade da versão 0.2

### Verified ingest — cópia com verificação

Selecione o cartão, o destino principal, opcionalmente um SSD espelho e um novo manifesto JSON. A ferramenta copia os arquivos regulares, inclusive metadados de câmera, verifica SHA-256 e preserva a estrutura das pastas. Se o destino já contém um arquivo idêntico, ele é verificado sem ser sobrescrito; conflitos são relatados.

### Verify copy — conferência posterior

Selecione um manifesto JSON e a pasta do SSD. O OpenPost compara os hashes registrados com o conteúdo atual e sinaliza arquivos ausentes ou diferentes.

```sh
python3 -m openpost ingest "/Volumes/CARD_A" "/Volumes/SSD/Projeto/CARD_A" \
  --mirror "/Volumes/BACKUP/Projeto/CARD_A" \
  --report "/Volumes/SSD/Projeto/card_a.json"
python3 -m openpost verify "/Volumes/SSD/Projeto/card_a.json" "/Volumes/BACKUP/Projeto/CARD_A"
```

Um relatório completo pode conter falhas: confira os resultados individuais. Use discos físicos independentes, não modifique os arquivos durante a cópia e nunca formate o cartão apenas com base no manifesto. O sistema não replica pastas vazias ou atributos de sistema de arquivos; arquivos extras no destino não são verificados. Em discos sem hard links, o processo pode exigir espaço temporário adicional.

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
