# OpenPost — guia rápido em português

O OpenPost é uma ferramenta local e de código aberto para preparar mídia antes da edição. Não envia arquivos para a internet e não altera nem apaga a mídia original.

## Versão 0.5.0 · Abrir pelo Finder

Baixe o **ZIP para macOS** em [Releases](https://github.com/matheusmaia02-bit/openpost/releases).
Descompacte e arraste OpenPost.app para Aplicativos. O pacote reutiliza o Python
com Tk e o FFmpeg locais. Ainda não há assinatura ou notarização da Apple.
Veja os requisitos e as instruções no [guia para Mac](MAC.md).

![Tela de proxies com dois clipes de demonstração](proxies.png)

Em **Proxies**, escolha arquivos da mesma pasta ou uma pasta inteira. Confira
o destino, o formato e a altura. Clique em **Gerar proxies**. Acompanhe o
tempo restante estimado do clipe e exporte o relatório do lote em CSV.
A redução considera somente os proxies criados no lote. A imagem acima
mostra uma execução de demonstração no Linux.

Em **Ajustes**, confira as versões e pastas do FFmpeg e FFprobe. O modo
automático prioriza o Homebrew no Mac, evita o FFmpeg 7.0 original quando
possível e tenta outro par instalado se detectar a incompatibilidade de
cabeçalho MP4 observada no [teste de campo com o DaVinci](FIELD-TEST.md).
A escolha manual vale apenas para a sessão.

## Novidade da versão 0.3 — descompressão anamórfica

A aba **Conversão** permite corrigir a proporção do take e gerar um novo vídeo, sem modificar o original.

1. Selecione o vídeo e um caminho novo de saída: MOV para ProRes 422 ou MP4 para H.264.
2. Informe o multiplicador adicional da proporção horizontal (por exemplo 1.33, 1.5 ou 2). Use 1 se o vídeo já estiver com a exibição correta, inclusive por metadados.
3. Escolha 1080p ou 2160p em 16:9, Scope (2.39:1 aproximado), vertical ou Native (sem canvas fixo).
4. Escolha **fit** para preservar o quadro inteiro com barras ou **crop** para preencher o quadro cortando bordas.
5. Clique em **Prévia das dimensões** antes de converter.

```sh
python3.12 -m openpost convert "take.mp4" "take_desqueezed.mov" --squeeze 1.5 --canvas 1080p --framing fit --preset prores
```

Por enquanto a ferramenta não aplica LUT, correção de cor ou conversão HDR. Arquivos rotacionados, HDR identificados e entrelaçados identificados são recusados. Teste com material da câmera antes de usar no fluxo da produtora. O modo em lote está disponível na linha de comando: informe uma pasta de origem e uma pasta de destino separada.

## Novidade da versão 0.2

### Verified ingest — cópia com verificação

Selecione o cartão, o destino principal, opcionalmente um SSD espelho e um novo manifesto JSON. A ferramenta copia os arquivos regulares, inclusive metadados de câmera, verifica SHA-256 e preserva a estrutura das pastas. Se o destino já contém um arquivo idêntico, ele é verificado sem ser sobrescrito; conflitos são relatados.

### Verify copy — conferência posterior

Selecione um manifesto JSON e a pasta do SSD. O OpenPost compara os hashes registrados com o conteúdo atual e sinaliza arquivos ausentes ou diferentes.

```sh
python3.12 -m openpost ingest "/Volumes/CARD_A" "/Volumes/SSD/Projeto/CARD_A" \
  --mirror "/Volumes/BACKUP/Projeto/CARD_A" \
  --report "/Volumes/SSD/Projeto/card_a.json"
python3.12 -m openpost verify "/Volumes/SSD/Projeto/card_a.json" "/Volumes/BACKUP/Projeto/CARD_A"
```

Um relatório completo pode conter falhas: confira os resultados individuais. Use discos físicos independentes, não modifique os arquivos durante a cópia e nunca formate o cartão apenas com base no manifesto. O sistema não replica pastas vazias ou atributos de sistema de arquivos; arquivos extras no destino não são verificados. Em discos sem hard links, o processo pode exigir espaço temporário adicional.

## Opção para desenvolvedores no Mac (código-fonte)

1. Instale Python 3.10 ou mais recente e o FFmpeg. Se você já usa Homebrew, pode executar `brew install python@3.12 python-tk@3.12 ffmpeg`.
2. Extraia o pacote do projeto. Abra o Terminal na pasta que contém `pyproject.toml`.
3. Execute `python3.12 -m openpost gui`.

Se o Python não tiver Tkinter, use a versão do Python com Tk instalado ou execute a interface de linha de comando: `python3.12 -m openpost --help`.

### Media inventory — inventário

Selecione uma pasta de mídia e um novo arquivo CSV ou JSON. O relatório mostra os arquivos encontrados, os metadados (quando habilitados) e os grupos de cópias idênticas. Não remove duplicatas.

### Proxies

Selecione a pasta original e uma pasta de saída separada. Escolha ProRes Proxy (recomendado para o fluxo editorial inicial) ou H.264 e a altura máxima. A ferramenta mantém a estrutura das subpastas e ignora os proxies já existentes.

### Project folders — estrutura

Escolha uma pasta de projeto. O OpenPost cria pastas para footage, áudio, proxies, arquivos de projeto, gráficos, exports e documentos.

## Exemplo

```sh
python3.12 -m openpost init ~/Movies/MeuProjeto
python3.12 -m openpost scan ~/Movies/MeuProjeto/01_Footage --metadata -o ~/Movies/MeuProjeto/07_Documents/inventario.csv
python3.12 -m openpost proxy ~/Movies/MeuProjeto/01_Footage ~/Movies/MeuProjeto/03_Proxies --preset prores --height 720
```

### Pacote para Premiere e DaVinci (0.4 experimental)

```sh
python3.12 -m openpost nle-pack "01_Footage" "03_Proxies" --bundle "07_Documents/nle-handoff"
python3.12 -m openpost nle-verify "07_Documents/nle-handoff/proxy-map.json"
```

Também disponível na aba Premiere e Resolve. Gera mapa JSON/CSV com caminhos absolutos e hashes SHA-256, verifica quadros, duração, FPS, timecode, aspecto e áudio. Use três pastas independentes; a pasta do pacote precisa ser nova. O modo `--audit-only` apenas audita proxies existentes, que exigem revisão manual. Somente proxies criados nesta execução e aprovados pelas verificações ficam elegíveis. Arquivos sem timecode, com metadados insuficientes ou características especiais exigem revisão. O pacote inclui guia de vinculação manual e protótipos de painel UXP do Premiere Pro (25.6+) e script para Resolve. Os protótipos não foram testados dentro dos editores; use a vinculação manual como fluxo recomendado, trabalhe em uma cópia do projeto e confira o resultado. Verificar os hashes não garante compatibilidade visual ou de cor. Não publique manifestos de produções reais.

O projeto continua em fase inicial. Teste com suas mídias antes de usar em produção, principalmente arquivos HDR, RAW, anamórficos, VFR ou com áudio multicanal. A documentação completa em inglês está em [README.md](README.md).
