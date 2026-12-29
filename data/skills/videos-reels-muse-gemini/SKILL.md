---
name: videos-reels-muse-gemini
description: Faz episódios verticais 9:16 "E se você fosse..." (mínimo 60 s = 6 takes de 10 s) usando Muse (2 contas: preview e app desktop) para vídeo, Gemini no navegador para imagens e para analisar o vídeo inteiro, narração ElevenLabs (voz Will) e montagem ffmpeg, publicando em TikTok, Instagram e YouTube Shorts. Usar sempre que o pedido for gerar vídeo para TikTok/Reels/Shorts com IA, ou quando o assunto for o pipeline dos episódios "E se você fosse…".
---

# Vídeo vertical "E se você fosse…" — Muse (2 contas) + ElevenLabs + ffmpeg

## A REGRA-MESTRA (mudou a 29/12)

- **6 takes de 10 s = 60 s NO MÍNIMO.** 3 takes em cada conta Muse (preview: 1-3; desktop: 4-6).
  **O VÍDEO É A RÉGUA e a narração adapta-se a ele**, nunca o contrário: NÃO se corta take para
  caber na fala. Se a fala não enche o tempo, escreve-se MAIS texto (outra curiosidade); não se
  encurta o vídeo (o ep do beija-flor saiu 40,9 s por este erro).
- **Cenas primeiro, narração depois**: gera-se as 6 cenas → junta-se o vídeo de 60 s → analisa-se
  o vídeo (Gemini) → só então se escreve a narração contra o tempo real de cada take.
- **Gancho**: "**E se você acordasse amanhã e fosse um [bicho]?**" (com "**e fosse**", nunca
  "dentro de"). ~3 s de fala.

## Ordem de ataque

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
4. **Análise do vídeo completo no Gemini (navegador do preview, já aberto)**: enviar o mp4 de 60 s
   e pedir análise detalhada — o que se vê em cada take com tempos (0–10 s, 10–20 s…), o que muda
   dentro de cada take, transições, cenário, som/ambiente. É isto que dá o carimbo de tempo real
   para escrever a narração. Fazer nas primeiras 1-2 vezes do formato (a seguir já se sabe);
   depois só quando houver dúvida. O **mosaico** (1 quadro ≈5 s por cena; usar o python do Axio —
   o venv do VENDAS não tem PIL —, olhar com tool_ver_imagem e apagar a imagem) é só confirmação,
   se o Gemini não bastar — nunca antes da análise do vídeo completo.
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
   - **Áudio da cena (ambiente)**: medir `volumedetect` de cada clipe; ganho por cena até média
     **-33 dB** (≈13 dB abaixo da voz), cap +24 dB; fades 0,05/0,08 s. (Cenas noturnas vêm quase
     mudas: -61 dB → +24 dB.) Conferir o fundo **só na montagem**.
   - `loudnorm=I=-14:TP=-1.5:LRA=11` → conferir com `ebur128`.
   - **TÍTULO NO INÍCIO (capa)**: duas linhas `drawtext` (Segoe UI Bold) "E SE VOCÊ FOSSE" /
     "UM BEIJA-FLOR?", branco com borda preta, **só nos primeiros ~3 s**. Nunca o vídeo todo.
   - **Sem legenda queimada** (as plataformas geram automáticas).
8. **Validar**: ver o vídeo inteiro (tool_ver_video) e conferir a sincronia voz↔cena (Gemini no
   navegador quando preciso; obrigatório nas primeiras vezes; se o mp4 não couber no envio, mandar
   um trecho a crf 27 < 19 MB). Conferir duração ≥ 60 s.
9. **Publicar** nas 3 plataformas (secção Publicação abaixo).
10. **Limpeza e mesa**: fechar abas extras do preview, apagar temporários (mosaico, trechos) e
    **minimizar/fechar o Muse desktop e qualquer janela que abri** (`tool_operar_janela(acao='minimizar', janela=…)` ou `'fechar'`; regra `janelas-do-sistema`).

## Publicação e crescimento (o objetivo é público, não só views)

- **TikTok @axidesk** (`tiktokstudio/content` → botão "Carregar" → página de upload).
  * Ficheiro: `tool_operar_preview(acao='ficheiro', alvo=<mp4>)` no `input[type=file]`.
  * Se der "Falha no carregamento" (DNS/reset): `recarregar` e repor o ficheiro.
  * Descrição: escrever o texto **sem hashtags** primeiro, depois acrescentar os hashtags num
    segundo `escrever` e **conferir `document.querySelector('.caption').textContent`** — o TikTok
    já duplicou hashtags quando tudo ia numa escrita.
  * Publicar → abrir a lista; guardar o link `https://www.tiktok.com/@axidesk/video/<id>`.
  * **Legendas automáticas do TikTok: só no app (iOS/Android)** — o TikTok Studio web não tem.
- **Instagram @axidesk**: perfil → "Postar" (svg aria-label="Postar") → "Criar novo post" →
  **há 3 `input[type=file]`** (avatar etc.) → usar `seletor='input[type=file][accept*="video"]'` →
  aviso dos reels ("OK") → "Avançar" → "Avançar" → legenda → **"Acessibilidade"** → marcar
  **"Legendas geradas automaticamente"** → "Compartilhar" → esperar "Seu reel foi compartilhado".
- **YouTube Shorts — canal Axidesk** (`UCpWDqzx0aRnc0PlajsauuNg`): `https://www.youtube.com/upload`
  → `input[type=file]` → Título "… #shorts" + descrição com fontes e hashtags → "Avançar" →
  **"Não é conteúdo para crianças"** → "Avançar" → "Avançar" → **"Público"** → "Publicar" → link.
- **Descrição e hashtags (sempre antes de postar)**: frase que dá vontade de ver até ao fim +
  chamada para seguir; pesquisar **hashtags em alta** do nicho (`tool_buscar_web`, e ver o que as
  contas grandes usam); usar 4-6 misturando nicho + alcance. Guardar nesta skill o que funcionou.
- **Estratégia**: consistência no formato para crescer seguidores; quando houver público do nicho
  (animais/curiosidades), vender os produtos da VENDAS. Anotar views/curtidas de cada ep para
  decidir se/ quando trocar de formato.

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

## Gemini no navegador — duas funções

- (a) **imagens**: gerar/editar imagem de referência quando falta.
- (b) **análise do vídeo**: enviar o mp4 (de 60 s montado ou o final) e pedir a descrição por
  tempos de cada take, transições, cenário, som/ambiente e se a narração bate com a cena.
- Não gera vídeo (devolveu "high traffic / full capacity" 4× a 29/12 → abandonado para vídeo).

## Armadilhas conhecidas

- O gancho era "E se você acordasse amanhã **dentro de**" — errado: é "**e fosse** um [bicho]?".
- Não cortar take para caber na fala: 6 × 10 s = 60 s e a narração adapta-se (vídeo = régua).
- O Muse desktop fica aberto depois de usar → minimizar/fechar (`acao='minimizar'` ou `'fechar'`).
- O mosaico não substitui a análise do vídeo completo: mandar o mp4 ao Gemini primeiro.
- WanGP/Kandinsky 6 abandonado (áudio = drone grave).
- ElevenLabs `creative_generate_speech` não aceita `text` (é `prompt`).
- Prompts sem "VERTICAL 9:16" → Muse gera 16:9.
- No TikTok, colar texto + hashtags de uma vez duplica as hashtags na legenda.
- `tool_agendar_despertar` com `depois_de` já armou com a nota de outra área — conferir e rearmar por horário.
- Áudio dos clipes Muse: cenas 1-4 vêm a ~-17 dB (mais altas que a voz!) → medir e baixar sempre na montagem.
- Depois de publicar, **não deixar conversas/fluxos abertos**: fechar abas extras do preview e apagar ficheiros temporários (mosaico, trecho de validação).
