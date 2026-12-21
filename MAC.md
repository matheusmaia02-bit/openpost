OpenPost 0.5.0 · Início rápido no Mac

1. Descompacte o ZIP no Finder. Arraste OpenPost.app para Aplicativos.
2. Abra OpenPost. Em Ajustes, confira quais executáveis foram encontrados.
3. Em Proxies, escolha Arquivos ou Pasta. A pasta de destino sugerida fica ao
   lado dos originais. Use outro destino se a pasta de origem estiver num cartão.
4. Selecione ProRes Proxy e 720. Clique em Gerar proxies. Confira os arquivos
   antes de usar em edição e, se quiser, exporte o CSV do lote.
5. No Resolve, selecione os originais no Media Pool e use Link Proxy Media
   para indicar a pasta dos proxies. Confira a sincronia e o timecode.

O app inclui o código do OpenPost e usa as ferramentas locais. Requer Python
3.10+ com Tk e FFmpeg + FFprobe. A configuração prevista no Mac M4 é Python
3.12 com python-tk@3.12 e FFmpeg em /opt/homebrew/bin. Se já estão instalados,
não há comando de Terminal para uso normal. Instalação inicial via Homebrew,
apenas se faltar alguma ferramenta:
    brew install python@3.12 python-tk@3.12 ffmpeg

Arraste arquivos de uma mesma pasta ou uma pasta para o ícone do aplicativo
no Finder. O suporte a eventos de abertura no macOS ainda é experimental.
Se nada acontecer, use os botões Arquivos ou Pasta. Soltar diretamente sobre
o campo de origem depende da extensão opcional tkdnd no Tcl/Tk.

A pasta de destino deve ficar fora da origem. Um proxy existente é pulado,
sem presumir que pertence ao original. Os totais de volume consideram apenas
arquivos gerados com sucesso. A porcentagem pondera cada vídeo igualmente.
Tempo restante e velocidade são estimativas do vídeo atual informadas pelo
FFmpeg quando há dados suficientes. Não envie relatórios com caminhos privados.

Pré-lançamento sem assinatura Developer ID ou notarização. O macOS pode
bloquear a abertura. Confira a procedência do pacote e as orientações da Apple
antes de decidir abrir. Não desative as proteções do sistema.
https://support.apple.com/pt-br/102445

Código e licença: https://github.com/matheusmaia02-bit/openpost
