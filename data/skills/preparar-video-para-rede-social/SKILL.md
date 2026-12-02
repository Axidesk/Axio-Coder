---
name: preparar-video-para-rede-social
description: "Acelera, corta ou reencoda um video para caber no limite de uma rede social sem perder qualidade visivel. Usar quando o video for para o Instagram, TikTok, YouTube Shorts ou uma landing page."
author: Axio Coder
---

MEDIDO A 2026-12-02, ao preparar um video de 3:52 para o Instagram.

## ACELERAR SEM EDITAR (o pedido mais comum: "tem 4 min, precisa ter 1")

Nao corte nada — o tempo e que passa mais depressa:

```bat
ffmpeg -y -i ENTRADA.mp4 -map 0:v:0 -filter:v "setpts=PTS/<FATOR>" -an ^
  -c:v libx264 -preset slow -crf 16 -pix_fmt yuv420p -g 30 ^
  -movflags +faststart SAIDA.mp4
```

**O fator** e `duracao_original / duracao_alvo`. Meça a duracao real com `tool_info_video` antes de calcular — nunca a estime pelo nome do ficheiro. Ex: 232,7 s para 20 s = 11,635; para 30 s = 7,7567.

**`-an`** quando o video nao tem audio (confirme com `tool_info_video`: diz "sem faixa de audio"). Com audio, o caminho e `-filter:a atempo=<FATOR>` — mas `atempo` tem limite de velocidade e acima de ~2x e preciso encadear.

**O `-g 30`** (keyframe a cada segundo) e o que mantem a busca para tras rapida se o video for para uma pagina. Para rede social nao e critico, mas nao custa.

**`-movflags +faststart`** poe o indice no inicio: o video comeca a tocar antes de terminar de descarregar.

## AS DUAS ARMADILHAS QUE CUSTARAM UMA RODADA

1. **O `crf` por omissao (23) esmaga um video acelerado.** Medido: o primeiro passe saiu com **70 kbit por quadro** a 1754x1126 — mole, a imagem parece suave por compressao e nao por ser nitida. Com `-crf 16` e `-preset slow` foi para **187 kbit por quadro** (14 MB em 20 s) e a diferenca ve-se.
2. **Um ficheiro a meio de escrita parece corrompido.** `tool_info_video` sobre um MP4 que o ffmpeg ainda esta a gravar devolve `moov atom not found` — nao e erro do encoder, e o indice que ainda nao foi escrito. Confirme que o processo terminou (`tool_listar_processos` com `esperar`) antes de medir.

## O NUMERO QUE DECIDE A QUALIDADE
`kbit por quadro = bitrate_total / fps`. A 1754x1126, **abaixo de ~120 kbit/quadro a imagem le-se como suave**. O `tool_info_video` avisa quando passa disso — leia o aviso em vez de confiar no tamanho do ficheiro.

## A PROVA (nao basta o ffprobe dizer que correu)
Extrais o **primeiro e o ultimo quadro** dos dois ficheiros e monta-os lado a lado; olha. Foi assim que se confirmou que um video acelerado comecava e acabava no mesmo conteudo do original, com o texto ainda legivel.

```bat
ffmpeg -y -ss 0 -i ENTRADA.mp4 -frames:v 1 a.png
ffmpeg -y -sseof -0.1 -i ENTRADA.mp4 -frames:v 1 b.png
```

## LIMITES DAS REDES (os que costumam apertar)
Instagram Reels: ate 90 s no feed, 15 min nos Reels. TikTok: 10 min. Shorts: 60 s. Confirme na altura — estes numeros mudam. O utilizador pediu 20 s e 30 s para comparar; gerar as duas versoes de uma vez custa menos que perguntar.

## AO ENTREGAR
Diga duracao, resolucao, bitrate e tamanho de cada versao, e **que nada foi cortado** — so o tempo passou mais depressa. Se o video original tiver audio e a versao acelerada ficar sem ele, isso tem de ser dito.
