---
name: videos-reels-muse-gemini
description: Faz episódios verticais 9:16 "E se você fosse..." (mínimo 60 s = 6 takes de 10 s) usando Muse (2 contas: preview e app desktop) para vídeo, Google Modo IA (google.com) para analisar o vídeo inteiro e Gemini só para imagens, narração ElevenLabs (voz Will) e montagem ffmpeg, publicando em TikTok, Instagram e YouTube Shorts. Usar sempre que o pedido for gerar vídeo para TikTok/Reels/Shorts com IA, ou quando o assunto for o pipeline dos episódios "E se você fosse…".
---

# Vídeo vertical "E se você fosse…" — Muse (2 contas) + ElevenLabs + ffmpeg

## A REGRA-MESTRA (atualizada a 29/12 23h)

- **6 takes de 10 s = 60 s NO MÍNIMO.** 3 takes em cada conta Muse (preview: 1-3; desktop: 4-6).
  **O VÍDEO É A RÉGUA e a narração adapta-se a ele**, nunca o contrário: NÃO se corta take para
  caber na fala. Se a fala não enche o tempo, escreve-se MAIS texto (outra curiosidade); não se
  encurta o vídeo (o ep do beija-flor saiu 40,9 s por este erro; o teste de 70 s montado no padrão
  novo — `conteudo/teste/` — ficou com 66,5 s e fala a cobrir ~85% dele).
- **Cenas primeiro, narração depois**: 6 cenas → junta-se o vídeo inteiro (60 s+) → **analisa-se
  o vídeo no Google Modo IA** (não no Gemini — ver "Gemini no navegador") → só então se escreve a
  narração contra o tempo real de cada take.
- **A fala cobre o vídeo todo (~85–90% do tempo)**: 1 ideia por take, frases de ~3–9 s dentro dos
  10 s do respetivo take; onde sobrar, acrescenta-se curiosidade, nunca silêncio longo.
- **Silêncio ANTES da ação (detalhe de documentário, pedido do dono)**: nos momentos de ação forte
  (o braço a agarrar o caranguejo no polvo; o beija-flor a voar para trás e a ficar de cabeça para
  baixo nos 0:35–0:36) deixa-se **1–2 s só com o som do vídeo** e a frase entra quando a ação
  acontece. No teste: T4a acaba aos 32,28 s, **pausa de 1,22 s**, e "…e de cabeça para baixo" cai
  nos 35–37 s da acrobacia.
- **Gancho**: "**E se você acordasse amanhã e fosse um [bicho]?**" (com "**e fosse**", nunca
  "dentro de" nem "acordasse amanhã dentro de"). ~3 s de fala; depois ~1 s de pausa e a 1ª frase
  de conteúdo entra ainda dentro do take 1.

## Ordem de ataque

> **Publicação por API** (YouTube **ligado**, `tool_publicar_video`; **Instagram ligado** — token SUAT em
> `meta_app.chave`, `tool_publicar_instagram`; **Configurações → Conectores** tem botão **Conectar/Desconectar** por OAuth
> para YouTube, Instagram (redirect HTTPS `https://axidesk.com/oauth/instagram`, ficheiro estático no Firebase Hosting
> `AXIO/public/oauth/instagram/index.html`) e Gmail/Agenda/Drive; **TikTok**: app Axidesk criada, domínio verificado,
> sandbox com @axidesk — falta o vídeo demo e o Submit for review; credenciais em `tiktok_app`): ler
> `references/10-publicacao-apis.md`.

1. **Roteiro-esqueleto** (`conteudo/epNN/roteiros/NN_titulo.md`): 6 curiosidades/fatos (1 ideia
   por take), cada número com fonte oficial; bíblia visual do animal (para repetir nos prompts).
   Aqui ainda NÃO se fixa a duração da fala — isso escreve-se no passo 5.
2. **6 prompts — Muse (2 contas)**. Gemini já NÃO gera vídeo (só imagens no navegador).
   - Conta A = **Muse no preview** (muse.ai, aba fixada) → takes 1-3.
   - Conta B = **Muse desktop** (`Facebook.Muse`, `Muse.Root.exe`) → takes 4-6.
   - **3 vídeos por conta por dia** (= 6 takes de 10 s = 60 s de episódio). Não passar de 3 em cada.
   - Prompts em inglês, um por take, sempre com: `VERTICAL 9:16 PORTRAIT video, 1080x1920, full-frame vertical, no black bars, no widescreen, no text.` + bíblia visual + `10-second single continuous shot` + `<AUDCAP>Loud ..., no voices.</ENDAUDCAP>`.
   - **2-3 micro-cenas por take**: dentro dos mesmos 10 s pedir variação (ex.: "starts on …, then
     the camera moves to …, then …") para a narração poder acompanhar e o plano nunca ficar parado.
   - **ref.jpg**: enviar **UMA vez** por conversa, no primeiro prompt; nos seguintes basta pedir
     "same bird as the reference" — o Muse é esperto o suficiente, NÃO reenviar a imagem em todo prompt.
   - **CONFERIR QUE ENVIOU DE FATO**: depois de clicar enviar, confirmar que a bolha do prompt
     aparece na conversa + estado "está processando"/"Criando vídeo". Só definir opções e clicar não basta.
3. **Baixar as 6 cenas** → `conteudo/epNN/cenas/1..6.mp4` (10,00 s cada) e **juntar num só mp4 de
   60 s** (concat ffmpeg simples, sem cortes) para a análise e a montagem.
4. **Análise do vídeo completo no Google Modo IA** (medido a 29/12 23h33): aba nova no preview
   (`#preview-nova` → abre https://www.google.com/) → `tool_operar_preview(acao='ficheiro',
   alvo=<mp4>)` (o `input[type=file]` já está no DOM, escondido: NÃO precisa abrir o menu
   "Adicionar ficheiros") → aparece o chip com o nome + "MP4" → clicar no chip **"Perguntar sobre
   ficheiros"** (`[data-azi="7"]`; ESTE CLIQUE LIMPA O CAMPO) → escrever a pergunta em
   **`#ti6dpd`** → **Enter** → navega para `google.com/search?…&udm=50…` e responde em ~10–15 s
   ("Resposta do Modo IA para <ficheiro> e <pergunta>"). Pedir a análise detalhada: por take de 10 s (o que se vê; o que
   muda e em que segundo; se há corte; som/ambiente) e a lista de segundos exatos dos eventos-chave
   (ex.: coração 0:13–0:14; de cabeça para baixo 0:34–0:37; língua 0:43–0:48; levanta voo 1:02).
   É este o carimbo de tempo real que serve de régua. O **mosaico** (1 quadro ≈5 s por cena; usar o
   python do Axio — o venv do VENDAS não tem PIL —, olhar com tool_ver_imagem e apagar a imagem) é
   só confirmação, nunca antes da análise do vídeo completo.
5. **Narração contra o tempo real (60 s)** — gravar em `roteiros/` a tabela com os tempos:
   - 0–3 s: gancho "E se você acordasse amanhã e fosse um [bicho]?".
   - 3–5 s: pausa de ~1-2 s; **a primeira frase de conteúdo já entra dentro do take 1** (que vai
     até aos ~10 s).
   - Uma ideia por take (≈10 s cada), a acompanhar o que a cena mostra; a última frase fecha.
     A fala tem de encher os 60 s, sem vazios longos e sem falar de cena que já passou.
     Total ≈ 55–60 s de fala: se ficar curta, acrescenta-se uma curiosidade; se comprida, corta-se texto.
6. **Áudio ElevenLabs** (`creative_generate_speech`): `prompt` (NÃO `text`),
   `voice_id: luS7emxs7T0hCBde2NTQ` (Will), `model_id: eleven_v4`, `generations_count: 1`,
   `flow_id` das chamadas seguintes; gravar `conteudo/epNN/audio/1..6.mp3`.
7. **Montagem** (`conteudo/epNN/e_se_voce_fosse_<animal>.mp4` — na RAIZ da pasta do ep, ≥ 60 s):
   - **Usar os 6 takes INTEIROS** (10 s cada = 60 s). Transição **fade/xfade de 0,8–1,5 s entre
     takes só quando ajuda** (não em todos).
   - Voz: highpass 90 Hz; nivelar cada voz para média -20 dB.
   - **Áudio da cena (ambiente)**: NÃO é valor fixo — medir `volumedetect` de cada clipe e escolher o
     ganho de cada um para o ambiente ficar claramente abaixo da voz (~10-15 dB; no teste deu ~-33 dB
     com a voz a -20 dB, mas cada vídeo tem o seu áudio e a decisão é por medida/audição). Cap
     +24/+26 dB só para cenas quase mudas (ex.: -61 dB → +24). Fades 0,05/0,08 s. Conferir o fundo
     **só na montagem**.
   - `loudnorm=I=-14:TP=-1.5:LRA=11` → conferir com `ebur128`.
   - **TÍTULO NO INÍCIO (capa, padrão do dono desde 29/12)**: CAIXA ALTA, **Archivo Bold** (ficheiro
     `conteudo/fontes/Archivo-Bold.ttf`; se faltar: baixar
     `https://raw.githubusercontent.com/google/fonts/main/ofl/archivo/Archivo%5Bwdth%2Cwght%5D.ttf`
     e instanciar wght=700 com fontTools.varLib.instancer), **branco, sem borda, sem sombra, sem
     fundo**, fontsize 56 (cabe em 980 px), 2 linhas ("E SE VOCÊ ACORDASSE AMANHÃ" /
     "E FOSSE UM BEIJA-FLOR?"), fade 0,25→0,6→2,75→3,1 s — **só nos primeiros 3 s**.
   - **Sem legenda queimada** (as plataformas geram automáticas).
8. **Validar**: ver o vídeo inteiro (tool_ver_video) e conferir a sincronia voz↔cena (Google Modo IA
   quando preciso; obrigatório nas primeiras vezes; se o mp4 não couber no envio, mandar
   um trecho a crf 27 < 19 MB). Conferir duração ≥ 60 s.
9. **Publicar** nas 3 plataformas (secção Publicação abaixo).
10. **Limpeza e mesa**: fechar abas extras do preview, apagar temporários (mosaico, trechos) e
    **minimizar/fechar o Muse desktop e qualquer janela que abri** (`tool_operar_janela(acao='minimizar', janela=…)` ou `'fechar'`; regra `janelas-do-sistema`).

## Montagem — receita validada a 29/12 23h (teste beija-flor: 7 takes de 10 s → 66,5 s)

- Vídeo: 1080x1920, fps=24; `scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920`
  (a cena 2 do ep01 era 720x1280 e sobe aqui). xfade só onde ajuda: 1,0 s nos cortes 1→2, 4→5 e
  1,5 s no 5→6 (total 70 − 1 − 1 − 1,5 = 66,5 s); nos outros `concat` (corte seco).
- Ambiente (áudio dos clipes): medir `volumedetect` mean de cada cena → escolher o ganho de cada uma
  para o ambiente ficar ~10-15 dB abaixo da voz (no teste deu -33 dB com a voz a -20 dB; NÃO é um
  valor fixo — depende do áudio de cada vídeo). Cap ~26 dB nas cenas quase mudas (cena 6 vinha
  -61 dB → +26). acrossfade nas mesmas transições do vídeo (mesmos d).
- Voz: `highpass=f=90`, ganho até mean **-20 dB**, `adelay=<ms>:all=1` por frase, `amix`
  normalize=0; depois `amix` com o ambiente (duration=first) → `loudnorm=I=-14:TP=-1.5:LRA=11`
  → conferir `ebur128` (-14,5 LUFS no teste) e `volumedetect` (max -1,2 dB).
- Frase a frase: tempos do teste em `conteudo/teste/roteiros/roteiro_beija_flor_teste.md`.
  Conferir depois com whisper (transcrição) e com o envelope RMS (onde começa cada fala).

- **QUEM MONTA O VÍDEO FINAL: o código (ffmpeg), NÃO o Muse** (decidido a 30/12). O Muse se oferece
  para "gerar em partes e juntar depois", mas: (a) a montagem dele gastaria mais um take do dia
  (7 em vez de 6; o orçamento é ~18 takes de 10 s/semana por conta); (b) não dá controle do tempo
  exato de cada fala, do xfade nem do loudnorm; (c) o pipeline ffmpeg já está validado (66,5 s,
  −14,5 LUFS, pausa antes da ação). Os takes continuam a vir das 2 contas Muse (3+3) e a junção
  fica no código.

## Publicação e crescimento (o objetivo é público, não só views)

MEDIDO A 29/12 num treino real nas 3 plataformas, SEM publicar (upload feito e descartado nas 3).

### A descrição — PADRÃO (TikTok e Instagram IGUAIS; no YouTube vai SEM repetir o título)

Formato para TikTok e Instagram (o Instagram só mostra ~125 caracteres antes do "... mais" — a 1ª
linha é o headline; o TikTok lê a legenda como input de categorização; a legenda é SEO):
```
Ep. 1 — E se você fosse um beija-flor?

Coração a 1.200 bpm, asas 70 vezes por segundo, língua bifurcada e torpor de -28 °C.

Comenta qual animal eu abro amanhã.
#ciência #fatos #natureza #beijaflor #curiosidades
```
- 1ª linha "Ep. N — E se você fosse um [bicho]?" (o episódio); linha em branco; parágrafo curto e
  factual com os números mais fortes — o que vem depois **varia por episódio** (anatomia, comportamento,
  o que o roteiro trouxer); NÃO é fórmula fixa.
- CTA "Comenta qual animal eu abro amanhã." (pede comentário, um sinal de distribuição).
- 4–6 hashtags, pesquisadas em alta antes de postar (`tool_buscar_web`); nunca um bloco de 15-20.
- **NUNCA fontes, links nem "fontes:" na descrição pública** — as fontes vivem só no roteiro interno;
  a descrição fala de curiosidades/anatomia, não de bibliografia.
- **YouTube**: o TÍTULO é "Ep. N — E se você fosse um [bicho]?" (medido no EP01 e no EP02: SEM
  "#shorts") e a **descrição NÃO repete o Ep./título** (começa logo no parágrafo factual + CTA +
  hashtags) — no YouTube o "Ep. N…" é o título, não a 1ª linha da descrição. É a ÚNICA diferença
  entre as 3 plataformas.
- Exemplo publicado no YouTube (EP02 polvo, 30/12; a descrição do TikTok/Insta leva o "Ep. 2 — E se
  você fosse um polvo?" como 1ª linha e o resto igual):
```
Três corações, sangue azul e dois terços dos neurônios nos braços — um braço cortado ainda agarra comida sozinho. Sem concha e sem ossos, você passaria por frestas onde parecia não caber ninguém. E cada ventosa sentiria o gosto do que toca.

Comenta qual animal eu abro amanhã.
#ciência #fatos #natureza #polvo #curiosidades
```
- 2–3 frases factuais (~300–350 chars) bastam: os números mais fortes do episódio, nada de lista
  longa nem bibliografia.

### TikTok @axidesk — MEDIDO 29/12

- URL: `https://www.tiktok.com/tiktokstudio/upload` (o `tiktokstudio/content` é a lista de conteúdo e
  NÃO tem botão "Carregar").
- Ficheiro: `tool_operar_preview(acao='ficheiro', alvo=<mp4>)` → o escolhedor acha o input escondido
  (`accept='video/*'`, fora de diálogo).
- Ecra de detalhes: descrição = `div.public-DraftEditor-content` (Draft.js). Escrever o TEXTO primeiro
  e as HASHTAGS num SEGUNDO `escrever` (funcionou: 213/4000, sem duplicar); o `.caption` das notas
  antigas já não existe — contar por `document.body.innerText.match(/\d+\/4000/)`.
- Publicar: `button[data-e2e="post_video_button"]`. Guardar link `https://www.tiktok.com/@axidesk/video/<id>`.
- Descartar: `button[data-e2e="discard_post_button"]` → modal "Descartar esta publicação?" → botão "Descartar".
- Botão "Texto"/"Sons"/"Editar" abre o **editor do TikTok** (linha do tempo); "Adicionar texto" cria um
  campo `div.tiptap ProseMirror`. Os botões desse editor (Texto, Cancelar, Salvar) ficam FORA do
  viewport (x≈1156) — clique por JS (o scrollIntoView não os trouxe).
- **Legendas automáticas do TikTok: só no app (iOS/Android)** — o TikTok Studio web não tem.
- Se der "Falha no carregamento" (DNS/reset): `recarregar` e repor o ficheiro.

### Instagram @axidesk — MEDIDO 29/12

- No feed: `<a>` com texto "Postar" (barra lateral) → diálogo "Criar novo post" ("Arraste as fotos e
  os vídeos aqui" / "Selecionar do computador") — não é um svg aria-label; é o link "Postar".
- Ficheiro: `tool_operar_preview(acao='ficheiro', alvo=<mp4>)` → input em diálogo, `accept` com
  `image/…,video/mp4,video/quicktime` (o escolhedor acerta).
- Passos: "Cortar / Avançar" → "Avançar" → "Editar / Foto da capa / Encurtar / Som ativado" →
  "Avançar" → **legenda**: `div[contenteditable][aria-label="Adicione uma legenda..."]` — escrever a
  legenda inteira de uma vez funcionou (212 chars).
- "Acessibilidade" → switch **"Legendas geradas automaticamente"** = o 4º `input[role=switch]` visível
  (os outros: "Adicionar rótulo de IA", "Programar conteúdo"…). O texto avisa: "Elas estão disponíveis
  somente nos aplicativos iOS e Android e podem demorar alguns minutos para aparecer" — no web liga o
  switch (checked=true) e o app gera.
- "Compartilhar" = publicar. Para sair sem publicar: `svg[aria-label="Fechar"]` → "Descartar post?
  Se você sair agora, suas edições não serão salvas." → botão "Descartar".
- No ecrã final há também "Compartilhar em: <perfil> / Facebook / Público", "Programar conteúdo",
  "Adicionar localização", "Adicionar colaboradores".

### YouTube Shorts — canal Axidesk (`UCpWDqzx0aRnc0PlajsauuNg`) — MEDIDO 29/12

> **CAMINHO NOVO (30/12): API oficial.** Subir ao YouTube sem browser: `tool_publicar_video`
> (acao='conectar' uma vez -> abrir a URL no preview; depois acao='enviar' com caminho, titulo,
> descricao, privacidade (`private`/`unlisted`/`public`), tags; acao='estado' mostra o canal).
> O fluxo pelo preview abaixo continua valendo para TikTok/Instagram e para o que é do Studio
> (idioma, legenda automática, capa). Prova: upload privado de teste pela API = 4,1 s. Limite:
> o escopo concedido (upload+readonly) não apaga — apagar é no Studio (Opções > Excluir).

- URL: `https://www.youtube.com/upload` → cai no **YouTube Studio** (`studio.youtube.com/.../videos/upload`)
  com o diálogo de upload aberto (`ytcp-uploads-dialog`).
- Ficheiro: `tool_operar_preview(acao='ficheiro', alvo=<mp4>)` → input em diálogo (índice 0 de 1).
- Passo "Detalhes": **2 `#textbox` contenteditable** — título `#textbox[aria-label^="Adicione um t"]`
  e descrição `#textbox[aria-label^="Fale sobre"]`. O título vem preenchido com o NOME DO FICHEIRO →
  escrever com `limpar=true`. Hashtags sugeridas: `#suggestion-0..` e `#add-button` "Adicionar tudo";
  o dropdown de hashtags abre por cima (Escape fecha).
- **OBRIGATÓRIO antes de "Avançar"**: responder "Este vídeo é destinado a crianças?" →
  `tp-yt-paper-radio-button[name="VIDEO_MADE_FOR_KIDS_NOT_MFK"]` ("Não é conteúdo para crianças").
  Sem isso o `#next-button` fica `disabled` (a página diz "Você precisa responder a esta pergunta").
- "Mostrar mais" = `#toggle-button` (se estiver fora do ecrã, dar `scrollIntoView({block:'center'})`
  por JS antes de clicar — o `clicar` não rola sozinho). Revela: Miniatura, Playlists, Público,
  Restrição de idade, Promoção paga, Parcerias, **Idioma do vídeo** (`ytcp-select` sem id → achar
  por texto "Idioma do v…" por JS, dar id temporário, clicar → `tp-yt-paper-item` "Português (Brasil)",
  há 2 iguais), Certificação de legendas, Data/Local, Licença, **Categoria** (default "Pessoas e
  blogs"), Comentários, Moderação, Quem pode comentar.
- **Definir o Idioma do vídeo = Português (Brasil) ANTES de mexer em legendas** (clicar Legendas sem
  idioma diz "Selecione o idioma do vídeo antes de adicionar as legendas").
- Passo "Elementos do vídeo" (`#step-badge-1`): Legendas = `#subtitles-button` "Adicionar" → diálogo
  "Adicionar legendas" com 3 botões: `#choose-upload-file` (Enviar arquivo), `#choose-transcript`
  (**Sincronização automática** → abre o editor de transcrição vazio "Insira as palavras que são
  faladas no vídeo") e `#choose-type-manually`. O X desse diálogo é o `#close-button` VISÍVEL (há 2
  `#close-button` no DOM e o primeiro está escondido → dar id ao que tem width>0).
- **As legendas automáticas (ASR) NÃO se pedem no upload**: o YouTube gera-as sozinho quando o idioma
  é suportado (Português está na lista oficial) e publica-as quando ficam prontas; para as ver/editar:
  Studio → menu **Legendas** → o vídeo → More. Falhas conhecidas (doc oficial): idioma não suportado,
  silêncio longo no início, som fraco, falas sobrepostas. (support.google.com/youtube/answer/6373554)
- Passo "Verificação inicial" (`#step-badge-2`): Direitos autorais e Diretrizes da comunidade → "Nenhum
  problema foi encontrado".
- Passo "Visibilidade" (`#step-badge-3`): Privado / Não listado / Público / Programar + "Há crianças
  neste vídeo?". Botão final = `#done-button` — com Privado diz **"Salvar"**; com Público diz **"Publicar"**.
- **PUBLICAR — medido a 30/12 no EP02 (polvo)**: escolher Público (`tp-yt-paper-radio-button[name="PUBLIC"]`,
  fica `iron-selected`; o `aria-checked` continua false, é a classe que conta) e clicar `#done-button`
  ("Publicar") abre o `ytcp-prechecks-warning-dialog` — *"Ainda estamos verificando seu conteúdo… Se
  você publicar agora, ele poderá ser limitado ou removido"* → clicar **"Publicar mesmo assim"**
  (botão do PRÓPRIO diálogo; "Ok" só fecha e o diálogo continua). Sai "Vídeo publicado" com o link
  `https://youtu.be/<id>` e o vídeo fica Público.
- **FORMATO PADRÃO = VERTICAL 9:16 (1080x1920) EM TODAS AS PLATAFORMAS, YouTube = SHORTS.** Os 6 takes
  do Muse são sempre verticais e o vídeo montado NUNCA muda para horizontal. Um 1920x1080 NÃO entra
  em Shorts — o YouTube põe-no em Vídeos como vídeo normal; só vertical/quadrado vai para Shorts.
  **EXCEÇÃO ÚNICA: o EP02 (polvo)** saiu horizontal porque já estava renderizado antes desta regra —
  NUNCA repetir. Do EP03 em diante: vertical 9:16, título no vídeo em ffmpeg, Shorts no YouTube,
  TikTok e Reels no Instagram (os três aceitam vertical).
- **Conferir depois de publicar**: `https://www.youtube.com/watch?v=<id>` mostra título/descrição;
  as legendas automáticas conferem-se em Studio → **Idiomas** → "Editar legendas" (a transcrição
  automática em pt-BR já lá estava ~1 min depois de publicar; NÃO clicar Salvar/Publicar ali sem
  mudar nada).
- **CAPA (miniatura) — SEMPRE OLHAR**: baixar `https://i.ytimg.com/vi/<id>/maxresdefault.jpg` (16:9;
  o `hqdefault.jpg` é 4:3 com barras pretas) e ver com tool_ver_imagem. Se a automática não servir:
  "Miniatura" → "Enviar arquivo" (imagem própria) ou "Selecionar no vídeo". No EP02 a automática
  (ventosa agarrando um caranguejo) ficou ótima → mantida.
- **TÍTULO NO VÍDEO pela plataforma — o YouTube NÃO tem**: o Editor do Studio só oferece Cortar,
  Desfocar, Áudio, Tela final, Cards de informações, Testes, Vídeo e Shorts (recorte automático) —
  não existe ferramenta de texto. No TikTok Studio há "Texto" (editor tiptap). Ou seja: no YouTube o
  título inicial sai no vídeo (ffmpeg, Archivo Bold) — a ideia de "inserir pela plataforma nas 3"
  só vale onde ELA tiver ferramenta de texto.
- **Fechar sem publicar**: X do diálogo = `#ytcp-uploads-dialog-close-button` ("Salvar e fechar");
  fechado ANTES de clicar "Salvar"/"Publicar" **descarta o envio** (medido: não aparece na lista do
  canal). Os erros "Mn" na consola do Studio são ruído interno do próprio Studio.

### Estratégia
- Consistência no formato para crescer seguidores; quando houver público do nicho (animais/curiosidades),
  vender os produtos da VENDAS.
- Anotar views/curtidas de cada ep para decidir se/quando trocar de formato.
- Antes de postar: `tool_buscar_web` para as hashtags em alta (não inventar; ver o que as contas grandes
  do nicho usam).
- Guardar aqui o que funcionou (views/curtidas por ep).

## Muse desktop (app) — medido a 2026-12-29

- App **`Muse.Root.exe`** (Store `Facebook.Muse`, v7.19). A janela principal nasce ESCONDIDA; o
  conteúdo é a janela **"Hatch"** (msedgewebview2, classe `Chrome_WidgetWin_1`).
- **Atalho global `Ctrl+Alt+Space`** → janela pequena "Muse" (quick chat): Edit AutomationId
  **`quick-chat-composer-input`**; botões `quick-chat-attach`, `quick-chat-send`,
  `quick-chat-expand-button`, `quick-chat-close-button`.
- Prompt: `tool_operar_janela(acao='escrever', janela='<hwnd>', alvo='#quick-chat-composer-input',
  texto=...)` → `clicar` em `#quick-chat-send` (UIA invoke funciona).
- Anexar referência: `#quick-chat-attach` → diálogo "Abrir" → Edit "Nome:" AutomationId **1148**
  (n:110) → SplitButton "Abrir" (n:114).
- Geração: ~2 min ("está processando" → "Reconstruindo vídeo" → "Re-codificando vídeo"). Entrega
  1080x1920, 10,00 s, 24 fps, h264+aac.
- **Baixar**: expandir (`quick-chat-expand-button`) → janela "Hatch" → `Mais opções` do vídeo
  (UIA expand) → **MenuItem "Salvar"** (UIA invoke) → "Salvar como" (PickerHost) → Edit
  **AutomationId 1001** (n:75) com o caminho completo → **Salvar n:80** (AutomationId 1; NUNCA `#1`).
- **AO ACABAR O USO, NÃO DEIXAR ABERTO** (regra do dono, 29/12): fechar o quick chat
  (`quick-chat-close-button` / `acao='fechar'`) e **minimizar** a janela Hatch/app
  (`tool_operar_janela(acao='minimizar', janela=<hwnd>)`) assim que o envio/descarga terminar.

## Muse web (preview) — medido a 2026-12-29

- Textarea: `[data-hatch-composer-prehydration-input="true"]`; enviar:
  `[data-pel-click="chat_send_message"]`.
- "Salvar": clicar no `[data-hatch-video-wrapper="true"]` → `[role=dialog]` → "Mais opções" →
  "Salvar" → janela nativa "Salvar como" → caminho completo no Nome → Enter → fechar o diálogo.
- **Cota**: a conta do preview (plano gratuito) tem **cota semanal por uso** (~17 vídeos/semana;
  a 29/12 estava 47% usada, repõe 5/1 12:10 WET). Perguntar "how many videos can I generate per
  day on my current plan". Conta desktop: cota própria — conferir também no chat.

## Google Modo IA / Gemini no navegador (preview) — grátis, preferir à API

- **PADRÃO (medido a 29/12 23h33): Google Modo IA numa aba nova do preview**, para VÍDEO (qualquer
  duração, >10 s incluído) e também para imagem/ficheiro — 100% grátis e melhor que o Gemini:
  1. `+` da barra de abas (`#preview-nova`) → abre **https://www.google.com/** (página inicial).
  2. `tool_operar_preview(acao='ficheiro', alvo='<caminho absoluto>')` — o `input[type=file]` já
     existe no DOM (índice 0 de 1, escondido); NÃO é preciso abrir o menu. O chip com o nome do
     ficheiro aparece na caixa ("… .mp4 | MP4 | A adicionar ficheiro").
  3. Clicar no chip **"Perguntar sobre ficheiros"** (`[data-azi="7"]`) → passa a "Ficheiro
     adicionado | Modo IA". ATENÇÃO: este clique **limpa o textarea** → escrever o prompt DEPOIS.
  4. Escrever o prompt no textarea **`#ti6dpd`** e premir **Enter** → navega para
     `google.com/search?q=…&udm=50…` (Modo IA) → resposta em ~10–15 s; o texto traz
     "Resposta do Modo IA para <ficheiro> e <prompt>".
  Teste real (29/12): mp4 do teste do beija-flor (66,5 s) → "Este vídeo de 1 minuto e 7 segundos
  apresenta… beija-flor… batimento cardíaco acelerado, agilidade do voo e adaptação térmica…".
  O prompt vai sempre na MESMA mensagem do ficheiro já anexado (anexar → "Perguntar sobre
  ficheiros" → escrever → Enter).
- **Gemini (gemini.google.com)** — só para **imagem** (e ficheiro curto): anexar pelo
  `input[type=file][accept*="image"]` → miniatura "Imagem enviada" → prompt em
  `div.ql-editor[contenteditable="true"]` → `button[aria-label="Enviar mensagem"]`. (Teste:
  `ref.jpg` → "Um beija-flor-de-garganta-rubra pousado num pequeno ramo fino…".) Vídeo no Gemini
  web está limitado a 10 s ("O Gemini pode analisar vídeos de até 10s").
- **imagens**: gerar/editar imagem de referência quando falta.
- Não gera vídeo (devolveu "high traffic / full capacity" 4× a 29/12 → abandonado para vídeo).

## Armadilhas conhecidas

- O gancho era "E se você acordasse amanhã **dentro de**" — errado: é "**e fosse** um [bicho]?".
- Não cortar take para caber na fala: 6 × 10 s = 60 s e a narração adapta-se (vídeo = régua).
- O Muse desktop fica aberto depois de usar → minimizar/fechar (`acao='minimizar'` ou `'fechar'`).
- **xfade + concat**: depois de um `concat` a timebase passa a 1/1000000 e o `xfade` seguinte dá
  "First input link main timebase do not match" → meter `settb=1/24` depois de cada concat
  (medido a 29/12 na montagem do teste).
- **Ordem dos episódios (29/12)**: EP01 = beija-flor, EP02 = polvo; a baleia saiu do canal.
- **Vozes ElevenLabs**: 1 chamada `creative_generate_speech` por frase, com o mesmo `flow_id`
  (`generations_count: 1`); ~9 chamadas para 9 frases (custo real ~380 créditos). Conferir a
  duração de cada mp3 antes de montar; `creative_get_flow_run_status` com todos os `session_ids`
  devolve `media[].words` (tempos palavra a palavra) — usar para alinhar a fala ao segundo exato.
- O mosaico não substitui a análise do vídeo completo: mandar o mp4 ao Gemini primeiro.
- WanGP/Kandinsky 6 abandonado (áudio = drone grave).
- ElevenLabs `creative_generate_speech` não aceita `text` (é `prompt`).
- Prompts sem "VERTICAL 9:16" → Muse gera 16:9.
- No TikTok, colar texto + hashtags de uma vez duplica as hashtags na legenda.
- `tool_agendar_despertar` com `depois_de` já armou com a nota de outra área — conferir e rearmar por horário.
- Áudio dos clipes Muse: cenas 1-4 vêm a ~-17 dB (mais altas que a voz!) → medir e baixar sempre na montagem.
- Depois de publicar, **não deixar conversas/fluxos abertos**: fechar abas extras do preview e apagar ficheiros temporários (mosaico, trecho de validação).
- **O teste em `conteudo/teste/` (beija-flor, 66,5 s) é só referência de montagem — NÃO se publica.**

## Antes de publicar: assistir o video de ponta a ponta (movido das preferencias, 31/12/2026)

- NUNCA publicar video (TikTok, Instagram, YouTube) sem antes ABRIR o arquivo final e assistir/olhar de ponta a ponta: conferir que e animacao de verdade e nao slideshow de imagens estaticas com narracao.
- Video montado so com imagens paradas + TTS NAO serve como entrega e nao se publica.
- A nomenclatura tem de ser honesta: se e rascunho/montagem, dizer 'rascunho', nunca 'episodio final'.
