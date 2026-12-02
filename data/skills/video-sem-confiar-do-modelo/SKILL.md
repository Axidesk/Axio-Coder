---
name: video-sem-confiar-do-modelo
description: "Ve um video com prova: folhas de contacto primeiro, audio medido antes de gastar whisper, e o Gemini so sob demanda - com os frames SEMPRE ao lado do que ele disse. Usar sempre que for preciso descrever, copiar ou julgar um video."
author: Axio Coder
---

MEDIDO A 2026-12-02, depois de o utilizador avisar: "vc pediu para o Gemini ver o
video, mas vc conferiu? ele pode alucinar". A partir daqui, NENHUM texto de modelo
sobre um video entra como facto sem os fotogramas ao lado.

## A REGRA

Um modelo de video (Gemini) descreve bem e inventa bem, com a mesma confianca nos dois
casos: nomes, ordens e detalhes finos saem errados sem aviso. A prova e barata -
os fotogramas custam segundos e nao dependem de chave nenhuma.

Ordem obrigatoria:

1. `tool_ver_video` sem `fonte` (padrao `auto` = local). Isto devolve as folhas de
   contacto numeradas, com o tempo de cada celula, os cortes de cena e os picos de
   movimento. OLHAR para as folhas.
2. So depois decidir se falta algum detalhe. Faltando, `fonte='gemini'` com `pergunta`
   especifica - e a ferramenta devolve as folhas JUNTO com o texto, para cruzar.
3. Se o texto do Gemini e a folha discordarem, a folha ganha. Dizer ao utilizador
   qual dos dois disse o que.

## O AUDIO NAO SE TRANS CREVE POR ROTINA

`tool_ver_video` mede o audio antes de chamar o whisper (`_analise_do_audio`,
em `src/backend/tools/video_visao.py`): banda da fala, graves, pausas e dinamica.

| medicao | leitura |
|---|---|
| pausas altas + banda da fala alta | voz -> vale transcrever |
| graves dominantes ou quase sem pausas | musica -> NAO transcrever |
| pico abaixo de 1% | mudo -> nao ha o que transcrever |

Provado a 2026-12-02 em tres casos reais: `INSTA.mp4` -> mudo; um Reels do Instagram ->
musica provavel (72% banda de fala mas 5% de pausas); voz sintetica do Windows ->
fala provavel (73% banda de fala, 25% de pausas).

Escapatória: `transcrever='sim'` forca, `transcrever='nao'` poupa o whisper num video
com musica. O `small` com GPU so entra quando a medicao manda ou o utilizador pede.

## ARMADILHAS MEDIDAS

- **18 MB** e o teto do envio direto ao Gemini. Acima disso a ferramenta cai para local
  e diz por que. Video de 4 minutos a 1080p passa facilmente - nao vale a pena insistir.
- **`gemini-2.5-flash` ja nao serve contas novas** (404). A cadeia e
  `gemini-3.8-flash` -> `gemini-3.5-flash` -> `gemini-3.5-flash-lite`.
- **A folha de contacto e o instrumento**, nao um extra: sem ela, "o que se ve no video"
  e a opiniao de um modelo.
- **Dois videos do mesmo assunto**: comparar folha com folha. Duas descricoes de texto
  do mesmo modelo parecem-se sempre.

## O QUE ISTO POUPA

Whisper `small` num video de 4 minutos custa minutos de GPU; a medicao do audio custa
~1 segundo e responde "nao vale a pena" com numeros. A folha de contacto custa ~2
segundos e responde o que o video MOSTRA, que e a pergunta na maioria das vezes.
