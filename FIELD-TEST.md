# Two camera clips, from the Mac to DaVinci Resolve

A field test of OpenPost **0.4.0** on a Mac mini M4 with 16 GB of memory.
The project owner used two production MP4 clips and chose ProRes Proxy
with a maximum height of 720 px. The operator reported that both MOV files
played correctly and linked manually in DaVinci Resolve. Source names,
customer data, footage and local paths are omitted.

| Sample | Original | Proxy | Reduction |
| --- | ---: | ---: | ---: |
| A | 671.8 MB | 43.4 MB | 93.5% |
| B | 708.4 MB | 59.0 MB | 91.7% |
| Both | 1,380.2 MB | 102.4 MB | 92.6% |

The percentages use the rounded sizes displayed by Finder. The combined
reduction is 100 × (1 − 102.4 / 1,380.2). Keeping originals and proxies
requires space for both sets, about 1,482.6 MB here.

## What failed first

The initial probe failed on both clips with `infe: version < 2 not supported`.
The first executable on the shell path came from a different video toolkit.
Starting OpenPost with the Homebrew bin directory first enabled both conversions.
The upstream [FFmpeg fix](https://ffmpeg.org/pipermail/ffmpeg-cvslog/2024-April/142643.html)
describes this MP4 header issue. Two automated tests also compared a macOS
temporary directory to its resolved path. Version 0.5 addresses both findings.

## Repeating the test

1. Work with copies of representative clips and an empty, separate target.
2. Generate the proxies and compare file sizes. Record the exact FFmpeg version.
3. Import the originals into a test project in Resolve. Select the clips in
   the Media Pool, choose **Link Proxy Media**, then select the proxy folder.
4. Check the proxy status. Switch between sources and proxies at the start
   and end, and check timecode, lip sync and channel layout separately.

The owner described processing as a few seconds. No stopwatch, source
duration, frame-by-frame analysis, audio channel audit or formal speed
benchmark was recorded. The result covers two clips and manual linking.
It does not validate the experimental adapters, Premiere, the new Finder
bundle, all Sony formats or a general compression ratio.

---

## Resumo em português

Na versão 0.4.0, a troca para o FFmpeg do Homebrew permitiu processar os dois
MP4 no Mac mini M4. O operador confirmou a reprodução dos MOV e a vinculação
manual no DaVinci Resolve. Os proxies somaram 102,4 MB, uma redução de 92,6%
em relação aos 1.380,2 MB dos originais. Os originais foram preservados.
O tempo foi relatado como poucos segundos, sem cronometragem. Este teste
não avaliou os scripts de vinculação automática nem a nova versão 0.5.0.
