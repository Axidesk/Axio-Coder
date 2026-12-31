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

## O PROMPT QUE PRODUZ UMA LEITURA UTIL (medido a 2026-12-08)

Um video de referencia para ANIMACAO nao precisa de "descreve o video": precisa de formato fixo,
senao o modelo devolve prosa bonita sem uma unica direcao de osso. Este prompt (pedido pelo
utilizador, que o usou no Gemini) devolveu 8 poses com instante de entrada, cada uma com tronco,
quadril, os dois bracos e os dois pes separados:

> Descreva exatamente e detalhadamente cada detalhe da movimentacao desse personagem nessa animacao.
>
> Regras da resposta:
> 1. Comece com um paragrafo de contexto: camera, personagem, roupa, cenario e o que ele faz em
>    linhas gerais.
> 2. Depois uma **Sequencia Cronologica e Biomecanica do Movimento**, em faixas de tempo no formato
>    `00:01 - 00:02 (nome curto da acao)`. Em cada faixa diga: o que o tronco faz, o que o quadril
>    faz, o que cada braco faz (esquerdo e direito, separados), o que cada perna e cada pe faz
>    (qual esta no shape, qual esta no ar ou no chao), e o que a prancha faz (inclinacao, direcao).
> 3. Depois **Padroes Fisicos e Detalhes de Animacao**: centro de gravidade, contrapeso entre
>    bracos e tronco, papel dos joelhos como amortecedores, e o que e artefacto de geracao por IA
>    (a nao copiar).
> 4. Nada de adjetivos vagos ("bonito", "natural", "fluido"): cada frase tem de nomear um SEGMENTO
>    DO CORPO e uma DIRECAO.
> 5. Nao resumir: se houver 8 poses diferentes em 9 segundos, quero as 8, com o instante exato em
>    que cada uma entra e a que sai.

O produto dessa leitura vive em `gerados/unreal/planos/skate_movimento_LEITURA.md` (padrao a repetir: um
.md por referencia, com o texto integral em cima e os ESTADOS reduzidos em tabela em baixo - o
texto diz o que se ve, a tabela diz o que se constroi).

## O QUE ISTO POUPA

Whisper `small` num video de 4 minutos custa minutos de GPU; a medicao do audio custa
~1 segundo e responde "nao vale a pena" com numeros. A folha de contacto custa ~2
segundos e responde o que o video MOSTRA, que e a pergunta na maioria das vezes.

## VER VIDEO/IMAGEM PELO GOOGLE MODO IA NO PREVIEW (movido das preferencias, 31/12/2026)

- SEMPRE que eu precisar de ajuda para VER/analisar vídeo, imagem ou ficheiro (conteúdo, tempos, descrição, sincronia) — em qualquer projeto — usar o Google Modo IA no navegador do preview do Axio (grátis e melhor) em vez da API paga.
- PADRÃO: abrir uma aba nova no preview (`+` #preview-nova → cai em https://www.google.com/) → `tool_operar_preview(acao='ficheiro', alvo='<caminho>')` (o input[type=file] já está no DOM, escondido; não é preciso abrir o menu) → clicar no chip "Perguntar sobre ficheiros" (`[data-azi="7"]`; este clique limpa o campo) → escrever o prompt no textarea `#ti6dpd` → Enter → navega para google.com/search?...&udm=50 (Modo IA) e responde em ~10–15 s, aceitando vídeos de qualquer duração.
- O prompt vai sempre na MESMA mensagem do ficheiro já anexado.
- O Gemini (gemini.google.com) fica só para IMAGEM (anexar em input[type=file][accept*="image"] → prompt em div.ql-editor[contenteditable="true"] → button[aria-label="Enviar mensagem"]); no Gemini web vídeo está limitado a 10 s.
- Para operar o preview de OUTRA área, usar ponte_preview.pedir(..., area='<chave>'); não usar "carregar" de outra área com o mesmo site de uma aba fixa.
