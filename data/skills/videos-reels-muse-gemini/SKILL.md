---
name: videos-reels-muse-gemini
description: Faz episódios verticais 9:16 "E se você fosse..." (~60-70 s) usando Muse (muse.ai) e Gemini (geração de vídeo) pelo preview do Axio, com narração ElevenLabs (voz Will) e montagem ffmpeg. Usar sempre que o pedido for gerar vídeo para TikTok/Reels/Shorts com IA, ou quando o assunto for o pipeline dos episódios "E se você fosse…".
---

# Vídeo vertical "E se você fosse…" — Muse + Gemini + ElevenLabs

## Ordem de ataque

1. **Roteiro** (`conteudo/epNN/roteiros/NN_titulo.md`): **7 takes × ~10 s** (final 60-70 s).
   - Cada take = 1 narração curta (≤ ~7 s de fala) + 1 cena.
   - Começar sempre com **"E se você fosse…"**. **Diversificar o conteúdo**: anatomia + curiosidades (não só corpo, não só curiosidade); **pesquisar na web** e cada número com fonte oficial; cada episódio tem de ser único.
   - **Um take pode ter um ou mais assuntos — é livre, não há regra**: 10 s a falar só de um tema é válido. Se falar só de um detalhe ficar massante, pode falar de dois, três ou quantos precisar dentro dos mesmos 10 s (ex.: os olhos e depois a nadadeira — **exemplo, não obrigação**). O que importa: o take inteiro faz sentido com o trecho de áudio que cai dentro dos 10 s.
   - Guardar também a **bíblia visual** do animal (repetida em todos os prompts, para o Muse e o Gemini fazerem o mesmo bicho).
2. **Takes (Muse 1-4, Gemini 5-7)** — gerar os 7 vídeos primeiro; o áudio ElevenLabs vem só depois do mosaico (passo 4).
   - Prompts (em inglês), um por take, sempre com: `VERTICAL 9:16 PORTRAIT video, 1080x1920, full-frame vertical, no black bars, no widescreen, no text.` + bíblia visual + `10-second single continuous shot` + `<AUDCAP>Loud ..., no voices.</ENDAUDCAP>`.
   - Muse: 1 pedido com as 4 cenas numa **conversa paralela nova** (`/thread/new`). Gemini: 1 pedido por vez (ver abaixo).
3. **Mosaico de conferência** (regra do dono, não julgar cena a cena): só quando os takes estiverem prontos, montar **1 imagem temporária** com 1 quadro de cada cena (contact sheet), ver com `tool_ver_imagem`, conferir ordem/enquadramento contra o roteiro e **apagar a imagem depois**. As cenas Muse/Gemini são de alta qualidade e já trazem áudio de ambiente.
4. **Áudio ElevenLabs** (`creative_generate_speech`): `prompt` (NÃO `text`), `voice_id: luS7emxs7T0hCBde2NTQ` (Will – Dramatic, Expressive and Resonant), `model_id: eleven_v4`, `generations_count: 1`; `flow_id` da 1.ª chamada nas seguintes; `creative_get_flow_run_status` → `download_url` → gravar `conteudo/epNN/audio/1..7.mp3`. Duração de cada mp3 tem de caber em 10 s (senão refazer ou reajustar a sincronização).
5. **Montagem** (`conteudo/epNN/e_se_voce_fosse_<animal>.mp4` — vídeo final na RAIZ da pasta do ep): cortes nos tempos do roteiro; voz Will (highpass 90 Hz) + o áudio de ambiente que já vem em cada cena.
   - **Conferir o fundo só NESTE momento (na montagem, com a narração já por cima)** — não conferir logo depois do download de cada cena, o fundo só se julga contra a voz. Ouvir o resultado e medir o espectro: se o ambiente competir com a narração, **baixar ~20-30%** nessa cena (no ep02 só uma cena precisou). Evitar fundo forte na faixa da voz.
   - Ambiência ElevenLabs SFX só se a cena não trouxer ambiente; eventos (coração etc.) no pico ~0,95 (receita validada no Gemini 10/10).
   - **Sem legenda queimada** (pedido do dono: as plataformas geram legenda automática).
   - Validar trecho de 10-15 s com `tool_ver_video` fonte='gemini' (pergunta do som) e **assistir o vídeo inteiro antes de publicar** (regra do dono).
6. **Publicar**: TikTok @axidesk (`tiktokstudio/content`) + **Instagram** (`instagram.com/axidesk`) + **YouTube Shorts** no canal Axidesk (`UCpWDqzx0aRnc0PlajsauuNg`; o outro canal é o errado).

## Muse — enviar e salvar (medido a 2026-12-29)

- Textarea: `[data-hatch-composer-prehydration-input="true"]`; enviar: `[data-pel-click="chat_send_message"]`.
- Responde rápido (10 s em ~1-2 min), nomeia os ficheiros; às vezes gera 720x1280 e depois "redimensiona" para 1080x1920 (a versão do diálogo é a boa); 720x1280 mantém 9:16 sem barras.
- "Sobrecarga do modelo" — ele **retenta sozinho**; não reenviar.
- **Salvar**: clicar no `[data-hatch-video-wrapper="true"]` → `[role=dialog]`; botões `aria-label="Ver <ficheiro>"` trocam de clipe; `Mais opções` → **"Salvar"** → abre a **janela nativa do Windows "Salvar como"** (título `blob:https://muse.ai/...`): escrever o **caminho completo** no campo "Nome" (ex.: `D:\Dropbox\2 - Startup\VENDAS\conteudo\ep03\cenas\1.mp4`) e Enter, via `tool_operar_janela`. Enquanto aberta, o ficheiro fica num `.tmp` em Downloads (cancelar apaga-o). Confirmar com ffprobe.
- **Fechar o diálogo ao terminar**: botão `[role=dialog] button[aria-label="Fechar"]` (o X no canto) — deixa a janela na conversa inicial.
- **Limite**: o Muse informa no chat (perguntar "how many videos can I generate per day on my current plan"). Medido a 29/12: plano gratuito, **sem limite diário fixo** — é **cota semanal por uso** (47% usado com 8 vídeos, 53% restantes, repõe 5/1 às 12:10 WET). Ou seja ~17 vídeos/semana: ~2 episódios (8 takes) e não 2 por dia. Conferir antes de pedir mais um episódio.

## Gemini — medido (2026-12-29)

- **Fluxo que funciona (preview, url `/u/3/app` = conversa nova)**: botão `Envio e ferramentas` → item **"Criar vídeo"** (`gem-menu-item`, centro CSS **(498,762)**) → botão `Proporção` → `menuitemradio "Retrato (9:16)"` → escrever no `rich-textarea div[contenteditable="true"]` → **clicar (990,902)** (botão "Enviar mensagem"). Confirmado pelo texto "I'm generating your video. This could take a few minutes".
- **O 'ponto' do tool_operar_preview é em px CSS do viewport (1331x1031)**, não na janela (1198x928). Clique por seletor/Enter/JS-click NÃO submeteram no Gemini; só o clique por ponto em (990,902).
- **1 pedido por vez + ESPERAR**: nunca pedir os 3 de uma vez. Mandar um, aguardar ele criar (2–5 min; a mensagem "I'm generating your video..." e depois "Your video is ready!"), e **não spammar** (regra do dono): se ficar em "generating", dormir e voltar depois; a sobrecarga devolve **"high traffic / at full capacity. Please try again later"** (aconteceu 3x).
- **Prompt**: SEM as negativas ("no black bars, no text, no voices") e SEM AUDCAP — isso já devolveu "Não tenho como te ajudar. Sou só um modelo de linguagem". Usar "Create a 10 second vertical 9:16 video: ..." e acabar com **"Natural sound: ..."**. Prompt com "no black bars..." + AUDCAP funcionou (gerou 2 vídeos) quando o dono usou, mas o reescrito é mais seguro.
- **Ele emenda na mesma conversa**: 1.º pedido → 10 s; 2.º → 20 s; 3.º → 30 s (com continuidade). **Conferir sempre** a duração do que ele entregou (ffprobe). Se quiser takes **separados**: conversa nova para cada um (confirmado: o mesmo prompt em conversas diferentes deu dois vídeos diferentes — `5.mp4` e `5b.mp4`).
- **Baixar**: botão `button[aria-label="Baixar vídeo"]` → janela nativa electron "Salvar como" (título `blob:null/...`) → campo **Nome AutomationId 1001** (escrever o caminho completo) → botão **Salvar = n:43 do mapa**. **NUNCA `#1`** (casa o ListItem '2.mp4' e abre diálogo de substituição!). Moldes mais antigos: 3 pontinhos → "Transferir vídeo".
- **Limite**: Plano Plus = 3 vídeos/dia; repõe na hora mostrada em `gemini.google.com/u/N/usage` ("É reposto às 17:09" / "22:09"). Pedido falhado por high traffic NÃO gastou cota (48% ficou igual), o que gastou foi a geração que saiu.
- Abrir uma conversa existente: `location.href='/u/3/app/<id>'` dentro do `avaliar` (o `carregar` normal saltava para outra conversa).

## Armadilhas conhecidas

- WanGP/Kandinsky 6 abandonado: vídeo ok, áudio só drone grave; Stable Audio do WanGP = lixo (NaN). **Não lançar WanGP.**
- ElevenLabs `creative_generate_speech` não aceita `text` (é `prompt`).
- Prompts sem "VERTICAL 9:16" → Muse gera 16:9.
- No Gemini, o limite conta gerações; re-tentar na mesma conversa soma.
- No TikTok, colar texto + hashtags de uma vez duplica as hashtags na legenda publicada.
- `tool_agendar_despertar` com `depois_de` já armou com a nota de outra área — conferir e rearmar por horário.
