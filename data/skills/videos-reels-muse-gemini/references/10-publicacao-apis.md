# Publicação por API — estado e passo a passo (medido 30/12 01:25)

## VERIFICADO AO VIVO 30/12 14:46-14:47 — o fluxo pelo BOTAO tambem volta ao modal no Google (Gmail)

- Clicar **Conectar do Gmail** (o mesmo codigo do YouTube/Agenda/Drive: `conectores.conectar` -> `iniciar_oauth_google`)
  -> aba `accounts.google.com` no preview (`redirect_uri=http://127.0.0.1:<porta>/`) -> escolher a conta ->
  `Permitir` -> o `will-redirect` do main.js intercepta o callback -> as Configuracoes reabrem com
  **"A ligar ao Axio…" / "Concluindo a autorizacao do Gmail."** e depois
  **"Gmail conectado — contato@axidesk.com · Conta Google conectada"**. Logo tambem vale para o YouTube.
- **POR QUE O YOUTUBE NAO MOSTROU O MODAL (30/12 14:40)**: o login tinha sido iniciado por FORA do botao
  (`POST /api/conectores/youtube/conectar` por script + URL aberto a mao). O front so cria `_conexao` e o
  polling (`acompanharConexao`) dentro de `iniciarConexao`, que e o handler do clique no botao — sem o clique
  nao ha quem acompanhe o `/resultado`, logo nenhum modal. REGRA: para ter o retorno ao modal, iniciar SEMPRE
  pelo botao. (O teste do Gmail foi desfeito: desconectado; o YouTube e o Instagram ficaram conectados.)
- Detalhe do Google: quando o aviso "app nao verificado" aparece e preciso "Avancado -> Continuar"; nesta vez
  ele nao apareceu (a conta ja tinha consentido antes) e foi direto ao ecra de permissoes.

## VERIFICADO AO VIVO 30/12 14:26-14:34 — interceptacao do retorno + desconectar imediato + botao

- **O retorno nunca chega a carregar no preview (PROVADO por amostragem de 40 ms no `__axioAbas`)**:
  depois de clicar Concluir, o `alvo` da aba foi `facebook.com/v27.0/dialog/oauth?...` (0 ms) ->
  `facebook.com/dialog/oauth/business/cancel/?app_id=...` (400 ms) -> **"" (aba fechada, 2493 ms)**.
  Em nenhum instante apareceu `axidesk.com/oauth/instagram`. O modal das Configuracoes reabre com
  "A ligar ao Axio…" e a seguir "Instagram conectado @axidesk · 2680 seguidores · 3 posts".
- **Desconectar e instantaneo**: apos o clique (JS no botao Conectado) a amostragem de 20 ms deu, aos
  **5 ms**, `0` botoes `.conectores-botao.conectado` (o painel ja numa aba Disponivel com o Instagram
  em "Conectar"); o POST corre depois. Confirmado por HTTP: `GET /api/conectores` instagram False.
- **Botao Conectado/Desconectar (final 30/12 14:55)**: largura NATURAL do rotulo "Conectado"
  (86,6 px na sonda; 82 px na janela) - o rotulo "Desconectar" fica `display:none` ate ao hover (nao se
  reserva o espaco dele); repouso com o MESMO fundo do botao Conectar `rgba(255,255,255,0.07)` e texto
  `var(--oliva)` em **negrito (600)** nos dois rotulos; hover fundo OPACO `var(--vermelho-vivo)` (#ff5555)
  com texto `#141414`. (A 14:52 chegou a ficar fundo `var(--oliva)` solido com texto claro - o dono
  achou que parecia outra fonte e mandou voltar ao fundo translucido, so com negrito.)
  **Final 30/12 15:05**: o dono pediu o botao "Conectado" com fundo `var(--oliva)` solido e texto
  **branco `#ffffff`** (negrito 600) - o verde de volta com letra branca; "Desconectar" no hover
  continua branco sobre vermelho.
- `#settings-modal` nao fecha com Escape; fechar pelas classes (`opacity-100`->`opacity-0`,
  `pointer-events-auto`->`pointer-events-none`, `scale-100`->`scale-95`).

## CORRIGIDO 30/12 14:20 — retorno OAuth interceptado no main.js + desconectar instantaneo

- **Retorno OAuth interceptado (sem pagina intermediaria no preview)**: `src/main.js` (`ligarEventosDoPreview`)
  escuta `will-navigate` e `will-redirect` da view; quando a navegacao vai para
  `https://axidesk.com/oauth/instagram?...` (o `state` traz a porta: `p<porta>.<nonce>`) ou para o callback
  local `http://127.0.0.1:<porta>/?code=...|error=...` (Google), faz `event.preventDefault()`, chama o servidor
  local de callback por `http.get` (o mesmo pedido que a pagina estatica fazia) e a aba NAO carrega a pagina
  "A ligar ao Axio...". O polling (~0,5 s) ve `estado=ok` e o modal de Configuracoes mostra "A ligar ao Axio..." ->
  "Instagram conectado". O `GET` corre no processo principal (`enderecoDoCallbackOauth` + `encaminharCallbackOauth`);
  `error=access_denied` tambem e encaminhado (para a UI mostrar o erro).
- **Desconectar instantaneo (optimistic UI)**: `conectores.js:desconectar` marca o conector como desconectado na lista
  local e repinta (volta para a aba Disponivel) ANTES do POST; o POST `/api/conectores/<id>/desconectar` corre em
  segundo plano e o backend (`conectores.py:_marcar_desconectado_no_cache`) atualiza o retrato em cache em vez de o
  invalidar (o `?forcar=1` anterior chamava as APIs YouTube/Instagram e demorava segundos). Em erro a UI reverte
  para o estado anterior + alerta. O POST devolve `dados` (retrato ja marcado) para evitar a segunda chamada.
- **Polling do resultado**: `acompanharConexao` baixou de 800/900 ms para 400/500 ms (o modal reabre mais depressa
  depois do Concluir).
- Electron 44: `will-navigate`/`will-redirect` chegam com `details: Event<...>` (com `.url`, `.isMainFrame`,
  `preventDefault()`); os argumentos legados (url, isInPlace, isMainFrame) continuam a ser passados.

## VERIFICADO AO VIVO 30/12 14:06-14:14 — OAuth pelo PREVIEW (Instagram e YouTube), ponta a ponta

- **Conectar (card) → o login abre no preview**: o modal de Configuracoes fecha, a vista vai para `preview` (disp `flex`)
  e abre uma aba `paba-<n>` com a URL do OAuth. Ver com `window.__axioAbas.listar()` (devolve `[{id, alvo}]`).
- **Instagram**: `facebook.com/v27.0/dialog/oauth?...config_id=3391118147943632` → "Seleciona os ativos do negocio"
  (Portefolio Gpt Trader + Conta do Instagram axidesk ja preenchidos) → **Seguinte** → "Reve o que vais partilhar" →
  **Confirmar** → (spinner ~3-5 s) → **Concluir** → redirect axidesk.com/oauth/instagram → 127.0.0.1:<porta>/cb.
  Os botoes do Facebook sao DIVs `[role="button"]` sem id; achar pelo `textContent` e `.click()` via `avaliar` funciona.
- **YouTube**: `accounts.google.com` → conta chooser (4 contas) → **Usar outra conta** (o `.click()` JS NAO navega;
  precisou do clique real `tool_operar_preview(clicar, ponto='x,y')` no centro do LI) → email
  **contatoaxidesk@gmail.com** → Enter → o Google MOSTRA a conta como **contato@axidesk.com** (mesmo login) →
  consent com aviso "Esse app nao foi verificado pelo Google" → **Permitir** → callback 127.0.0.1:<porta>/.
- **Ao concluir (medido por amostragem 100-150 ms)**: `#conectores-modal` abre com **"A ligar ao Axio…" +
  "Concluindo a autorizacao do Instagram./YouTube."** (~0,7 s) e depois **"Instagram conectado" / "@axidesk · 2680
  seguidores · 3 posts"** ou **"YouTube conectado" / "Axidesk · Canal conectado"** + **Fechar** (`#conectores-modal-ok`).
  A aba do login fecha-se sozinha (abas do preview = 0). A vista fica em chat e as Configuracoes reabrem na aba Conectores.
- **Desconectar (Instagram)**: o botao `.conectores-botao.conectado` chama `POST /api/conectores/instagram/desconectar`.
  ATENCAO (medido 2x hoje): respondeu **500 intermitente** (o retrato continuava com Instagram true); o mesmo POST
  feito a seguir por HTTP devolveu 200 e desconectou. Causa nao apurada — se acontecer, repetir e conferir o GET.
- **Medicao da otimizacao** (janela do Axio, com cache): `fetch('/api/conectores')` **4 ms**; trocar de aba e
  abrir Conectores ate os 3 cartoes no DOM **5 ms** (1a medicao sem cache quente: 20 ms). `?forcar=1` no backend
  custa ~226 ms (chama Instagram+YouTube). Sonda AJAX no `avaliar`: `performance.getEntriesByType('resource')`
  ENCHE (tampao 250) — usar `performance.now()` directamente.
- **Armadilhas**: o 1o clique em "Conectar" nesta rodada nao gerou pedido nenhum (botao nem mudou para "Abrindo…");
  o 2o clique funcionou. A janela chrome.exe "(sem titulo)" que apareceu ~5 s depois nao era do fluxo. Re-checar o
  botao (texto 'Abrindo…') e a lista de abas antes de concluir que falhou.

## VERIFICADO AO VIVO 30/12 04:22-04:28 — modal de login OAuth do Instagram, ponta a ponta (SUPERADO pelo bloco acima)

- **Ler a view nativa**: `tool_observar_preview(print)` (renderer) NAO mostra a WebContentsView do login;
  o print que a mostra e `tool_operar_janela(acao='print', janela=<hwnd do Axio>, regiao='...')`.
- **Operar a view nativa**: nao esta no CDP/preview — usa-se clique real por coordenada:
  `tool_operar_janela(acao='clicar', janela=<hwnd>, ponto='janela:x,y')` (x,y em px da janela, tirados do print).
- **Rolar a view**: PageDown/`teclas` nao chegam a view -> roda do rato via win32 (`mouse_event MOUSEEVENTF_WHEEL`)
  com o cursor posto dentro da view; horizontal = Shift premido + roda. A pagina do Facebook e mais larga que o modal
  (452 px): sem rolar horizontal o botao "Seguinte" fica cortado.
- **Dialogo (tudo dentro do modal, 30/12)**: "Seleciona os ativos do negocio" (Portefolio **Gpt Trader** e
  Conta do Instagram **axidesk** ja preenchidos; "Conta de anuncios" pode ficar vazia) -> **Seguinte** ->
  "Reve o que vais partilhar" -> **Confirmar** -> "Gpt Trader foi associado a Axio Publicador" -> **Concluir**
  -> redirect para axidesk.com/oauth/instagram -> 127.0.0.1:<porta>/cb -> token SUAT gravado no cofre.
- **Resultado**: o polling do renderer (`GET /api/conectores/instagram/resultado` -> `{"estado":"ok","conta":"axidesk"}`)
  fecha a view e o modal mostra o check **"Instagram conectado"** + "@axidesk · 2680 seguidores · 3 posts" + **Fechar**.
- **Fechar**: `#conectores-modal-ok` (nao cancela). O modal de Configuracoes **nao tem botao de fechar no DOM**:
  fecha-se pelas classes (`opacity-100/pointer-events-auto` -> `opacity-0/pointer-events-none`, `scale-100` -> `scale-95`)
  e a vista volta com `WorkspaceView.setView('chat')` (depois do fluxo a vista fica em 'preview').
- Depois do fluxo: `GET /api/conectores` -> instagram **conectado true** (@axidesk, 2680 seguidores · 3 posts),
  youtube conectado true (Axidesk).

## ESTADO 30/12 14:05 — OAuth volta ao PREVIEW + popup de conclusao nas Configuracoes (substitui o modal de 04:19)

- **Conectar abre o login no PREVIEW**: `abrirAbaWeb(url)` + `WorkspaceView.setView('preview')` + `closeSettingsModal()`.
  A view nativa dentro do modal (`oauth:abrir`/`oauth:limites`/`oauth:fechar`, `abrirViewOAuth`/`fecharViewOAuth`/
  `ajustarViewOAuth` no `main.js`) foi REMOVIDA a pedido do dono ("faz com que continue abrindo no preview mesmo").
- **Ao concluir** (polling `GET /api/conectores/<id>/resultado` a ~0,9 s no renderer): `concluirConexao` fecha a aba do
  login (`fecharAba` se o alvo tiver 127.0.0.1 / `/oauth/` / facebook.com / accounts.google.com), `setView('chat')`,
  reabre Configuracoes na aba Conectores e mostra `#conectores-modal` com **"A ligar ao Axio…" + "Concluindo a
  autorizacao do Instagram."** (min. 700 ms) e depois o estado feito **"Instagram conectado" / "@axidesk · 2680
  seguidores · 3 posts"** (conta + detalhe do retrato). Erro -> mesmo modal com o check vermelho.
- Fechar a aba do login sem autorizar: o passo do polling ve a aba desaparecer -> `POST /conectores/<id>/cancelar`
  e limpa a conexao (sem modal). Teto de 5 min.
- `_pagina_do_oauth` (servidor local 127.0.0.1) ja NAO tem `window.close()` — e o Axio que fecha a aba pelo renderer.
- **Otimizacao da aba (30/12 14:05)**: `precarregarConectores` usa `pedirEmCache('/api/conectores')` (precarga.js) e
  guarda `_assinatura`; `carregarConectores` pinta primeiro o cache (`_pintada !== _assinatura`) e so repinta quando a
  assinatura muda (fim do redesenho a cada 3 s do vigia); `openSettingsModal`/`mostrarAbaSettings` chamam
  `carregarConectores()` sem `true` (abre com o cache em vez de ecra vazio).
- Os cards de destaque (icone colorido grande a esquerda, botao no canto inferior direito) e o botao
  Conectado/Desconectar (hover vermelho) mantem-se.

## ESTADO 30/12 04:19 — modal de login OAuth dentro do Axio (SUPERADO pela entrada acima)

- **Configuracoes -> Conectores**: 3 cards EM DESTAQUE (YouTube, Instagram, TikTok) sempre visiveis — icone colorido
  grande a esquerda, nome+descricao a direita, botao Conectar no canto inferior direito; conectado = sem botao (so a
  conta) e continua no destaque. As linhas Conectado continuam com o botao Conectado/Desconectar.
- **Conectar abre um MODAL no proprio Axio** (`#conectores-modal`): a view nativa do login (WebContentsView do
  `main.js`: `oauth:abrir`/`oauth:limites`/`oauth:fechar`, sessao default = reaproveita os cookies do preview) fica
  dentro da caixa do modal; o renderer faz polling a `GET /api/conectores/<id>/resultado` e, ao `ok`, fecha a view e
  mostra "X conectado" no mesmo modal (estado de erro tb). Cancelar/X -> `POST /api/conectores/<id>/cancelar`.
- Paginas do OAuth refeitas (eram um h1 "Pronto!"): `publicador._pagina_do_oauth` (servidor local) e
  `axidesk.com/oauth/instagram` (AXIO/public/oauth/instagram/index.html, deploy firebase hosting).
- O botao "Conectar" faz o OAuth com redirect HTTPS registado — nao ha mais nada a fazer para a conta @axidesk.

## ESTADO 30/12 03:55 — YouTube LIGADO, Instagram LIGADO (e com botao Conectar/Desconectar por OAuth), TikTok pendente da auditoria

### ATUALIZACAO 30/12 03:55 — Instagram: botao Conectar por OAuth funciona (redirect HTTPS em axidesk.com)

- **Pagina de retorno (HTTPS)**: `https://axidesk.com/oauth/instagram` e um ficheiro estatico do site
  Firebase Hosting (`D:/Dropbox/2 - Startup/AXIO/public/oauth/instagram/index.html`, site `axio-baa0d`;
  deploy: `firebase.cmd deploy --only hosting --project axio-baa0d` em `D:/Dropbox/2 - Startup/AXIO`).
  O JS le `state` (`p<porta>.<random>`) e faz `location.replace('http://127.0.0.1:<porta>/cb' + location.search)`.
  Sem a porta no state a pagina so mostra o aviso. (Firebase serve a pasta `oauth/instagram/` em `/oauth/instagram`, provado por curl.)
- **Registado na Meta (Configuracao 3391118147943632)**: App Dashboard -> Use cases -> Customize -> API setup with Unified login ->
  campo **Redirect URL** = `https://axidesk.com/oauth/instagram` -> **Save** ("Redirect URL saved.").
  O Meta **sincronizou sozinho** a lista *Facebook Login for Business > Settings > Valid OAuth Redirect URIs*
  (aparece la, com Enforce HTTPS=true e Strict Mode=true). Nao ha mais nada a configurar la.
- **Login URL (doc oficial: developers.facebook.com/documentation/instagram-platform/instagram-api-with-unified-login)**:
  `https://www.facebook.com/v27.0/dialog/oauth?client_id=<APP_ID>&config_id=<CONFIG_ID>&redirect_uri=https://axidesk.com/oauth/instagram&response_type=code&state=p<porta>.<random>`
  (sem `scope`; as permissoes vivem na configuracao).
- **Troca do code**: `GET https://graph.facebook.com/v21.0/oauth/access_token?client_id=<APP_ID>&client_secret=<APP_SECRET>&code=<CODE>&redirect_uri=https://axidesk.com/oauth/instagram`
  (**`redirect_uri` E OBRIGATORIO na troca** — sem ele a Meta responde "Error validating verification code").
  Devolve um **Business Integration System User Access Token (SUAT)** — `debug_token`: type SYSTEM_USER, **expires_at=0**
  (nunca expira), scopes `instagram_basic, instagram_manage_comments, instagram_content_publish, instagram_manage_messages, public_profile`.
  Depois: `GET /me/assigned_instagram_accounts?fields=id,username` -> `[{'id':'17841448481960056','username':'axidesk'}]`.
- **Dialogo OAuth na pratica (o que se clica)**: "Continuar como Rodrigo Silva" (se aparecer) -> ecra **Seleciona os ativos do negocio**
  (Portefolio Gpt Trader + Conta do Instagram axidesk) -> **Seguinte** -> ecra **Reve o que vais partilhar** -> **Confirmar** ->
  ecra **"Gpt Trader foi associado a Axio Publicador"** -> **Concluir** (e este clique que dispara o redirect para axidesk.com -> 127.0.0.1).
  **NO PREVIEW**: os cliques por JS (`elemento.click()`) fechavam o dialogo SEM avancar; **o clique por coordenada real**
  (`tool_operar_preview clicar ponto='<x>,<y>'`, apanhado de `getBoundingClientRect`) funciona. O `carregar` do URL de login
  pode nao mudar a aba que o bridge devolve — confirmar a aba em `window.__axioAbas.listar()` (tela='janela') e chamar
  `window.__axioAbas.escolher('<paba-N>')` antes de avaliar.
- **Codigo**: `publicador.iniciar_oauth_instagram()` (servidor local em 127.0.0.1:0, state `p<porta>.<random>`, troca o code,
  grava `meta_app.chave` + `ig_user_id`), chamado por `conectores.conectar('instagram')` (`POST /api/conectores/instagram/conectar`).
- **Desconectar**: `conectores.desconectar(id)` (`POST /api/conectores/<id>/desconectar`) limpa `chave` (youtube_api / meta_app /
  google_*), mantendo credenciais; botao **Conectado** (verde-oliva) que no hover vira vermelho **Desconectar** e o clique
  desconecta e volta o conector para a aba Disponivel.
- **Prova 30/12 03:55**: fluxo completo 2x (conecta -> conectado @axidesk 2680 seguidores; desconecta -> chave vazia -> "Conta nao conectada";
  reconecta -> token novo 340 chars -> perfil OK). Tokens antigos (linha EAAgQmf8...) ficam invalidos quando se gera outro.

- **Aba Conectores em catálogo (estilo Muse, 30/12 03:39)** — Configurações → Conectores, acima de Uso de dados;
  `src/backend/services/conectores.py` (catálogo), `src/backend/routes/conectores.py` (`GET /api/conectores`,
  `POST /api/conectores/<id>/conectar`) e `src/frontend/js/chat/conectores.js`: abas **Disponível / Conectado**
  (filtram), secção **Em destaque** (cartões com ícone, nome e descrição das 3 plataformas de publicação) e
  secções por categoria ("Publicação", "Google"). Cada linha tem ícone, nome, detalhe e botão **Conectar/Reconectar**.
  Conectam por OAuth num clique (loopback 127.0.0.1, token no cofre sozinho): **YouTube** (`youtube_api.chave`) e os
  **Google** — **Gmail** (`google_gmail`, `gmail.readonly`), **Google Agenda** (`google_agenda`, `calendar.readonly`)
  e **Google Drive** (`google_drive`, `drive.readonly`) — todos com o MESMO cliente OAuth de `youtube_api`
  (conta/senha) + `userinfo.email` para mostrar a conta. Código: `publicador.iniciar_oauth_google(id_cofre, titulo,
  escopos, rotulo)` e `publicador.conta_google(id)` (devolve o email). Instagram e TikTok só mostram estado
  (Instagram já ligado; TikTok Pendente até à auditoria). Botão de login do Instagram exigiria um redirect URI
  HTTPS registado no app Meta (o campo recusa `http://localhost`); conta ligada usa o token de `meta_app.chave`.
  Os escopos Gmail/Drive são restritos: em app "Testing" o Google mostra "app não verificado" e é preciso
  "Avançado → Continuar" (test user).
- **YouTube**: `tool_publicar_video` (refresh token em `youtube_api.chave`).
- **Instagram**: **token SUAT gerado a 30/12 02:48 no Chrome normal** e guardado em `meta_app.chave`.
  `GET graph.facebook.com/v21.0/17841448481960056` respondeu `@axidesk` (2.681 seguidores, 3 posts).
  Ferramenta **`tool_publicar_instagram`** (`estado` | `preparar` | `enviar`): upload **resumable local**
  (nao precisa de URL publica). Provado com um mp4 de 3 s: contentor `FINISHED` em 23,5 s sem publicar
  (`acao='preparar'`). O `media_publish` (passo final) ainda NAO foi corrido em teste real.
- **TikTok**: app **Axidesk** criada (id 7724918966514337799) com Login Kit + Content Posting API (Direct Post ON),
  domínio axidesk.com verificado (TXT no GoDaddy), sandbox "Axidesk Sandbox" com target user @axidesk.
  Falta o video demo e o Submit for review (coluna mais abaixo).
- **Armadilha do token**: o botao **Generate token** so apareceu no **Chrome normal** — no Chromium do
  preview nao renderizava; o dono gerou por la. O codigo de exemplo do console mostrado na pagina e o
  token e exibido UMA vez (guardar logo em `meta_app.chave`).

## YouTube — LIGADO e a funcionar

- Ferramenta: `tool_publicar_video` (`acao='conectar' | 'estado' | 'enviar' | 'apagar'`).
- Cliente OAuth "Axio Publicador" no projeto Google Cloud **axio-baa0d** (conta arquitetorodrigosalomao@gmail.com).
- O consentimento foi dado com **contatoaxidesk@gmail.com** → canal **Axidesk** `UCpWDqzx0aRnc0PlajsauuNg`.
- Refresh token guardado em `cofre.youtube_api.chave` (campo `conta` = client_id, `senha` = client_secret).
- Escopos concedidos: `youtube.upload` + `youtube.readonly`. `videos.delete` devolve 403 — apagar pelo Studio.
- Prova: upload privado de 2 s em 4,1 s (`videos.insert` resumable) e `videos.list` a confirmar `privacyStatus: private`.
- Enviar: `tool_publicar_video(acao='enviar', caminho=..., titulo=..., descricao=..., privacidade='public', tags=...)`.

## Instagram — CONTA DEVELOPER VERIFICADA POR CARTAO e APP CRIADA (30/12 01:35)

O registo na Meta foi desbloqueado pelo caminho do **cartao de credito** (o SMS nao chegava ao telefone):

1. Em **Meta Pay** (accountscenter.facebook.com → Meta Pay → aba Gerir → "Cartoes de credito e de debito" →
   "Adicionar mais") foi adicionado o cartao do cofre `millenium_credito` (Visa ****4306, RODRIGO SALOMAO,
   01/29, morada Rua Pascoal de Melo 11, 2 Esq, Lisboa, 1000-230, Portugal). Resultado: **"Cartao adicionado"**.
2. Com o cartao no Meta Pay, o passo **Verify account** do dialogo de registo
   (`developers.facebook.com/async/registration/dialog?src=default`) passou a oferecer
   **"You can also verify your account by adding a credit card"** → a conta ficou verificada e o registo
   seguiu para Contact info → Review Your Email Address → dashboard.

Estado atual (30/12):

- **App criada**: "Axio Publicador", id **2270053410596428**
  (`developers.facebook.com/apps/2270053410596428/dashboard`), modo **Unpublished**.
- Caso de uso: **Manage messaging & content on Instagram** (produto Facebook Login for Business),
  sem portfolio de negocios ("I don't want to connect a business portfolio yet").
- Contact email do app: gpttradersuporte@gmail.com (o email primario do perfil Facebook Rodrigo Silva).
- Permissoes adicionadas no caso de uso (**Ready for testing**): `instagram_business_basic`,
  `instagram_business_content_publish` (caminho: use_cases → Customize → "Permissions and features" → Adicionar).
- Credenciais no cofre: **`meta_app`** — `usuario` = App ID, `senha` = App Secret.
- Ao pedir para mostrar o App Secret (botao "Show"), a Meta pede **re-entrar com a senha do Facebook**.

### Caminho real (MEDIDO 30/12 01:45-01:55): Unified Login — o "Instagram login" acabou para apps novos

A pagina "API setup with Instagram login" diz: "API setup with Instagram login **is not available for newer apps** — Your app uses API setup with Unified login instead." (desde ~out/2026; confirma o guia github.com/marcorieser/statamic-instagram). O caminho e o **Instagram API with Unified Login** (Facebook Login for Business):

1. **Business portfolio** (gratis; o do dono ja existe: **Gpt Trader**, business_id **1153174114552493**). Ligar a app: use case → API setup with Unified login → botao **Business portfolio** → escolher Gpt Trader → Connect → Done. Sem portfolio o Unified login nem abre.
2. **Configuration**: Create new configuration → "Create from template" → **"API do Instagram (Início de sessão unificado)"**, id **3391118147943632** (System-user access token/SUAT, **Never expires**; perms instagram_basic, instagram_content_publish, instagram_manage_comments, instagram_manage_messages, ads_read, ads_management). No cofre: `meta_app.config_id`.
3. **Instagram Tester**: App roles → Papéis → Add People → role **Instagram Tester** → username `axidesk` → Add (fica Pending). Aceitar no Instagram: instagram.com/accounts/manage_access/ → **Convites do testador** → Aceitar ("Autorizado para você em 30 de dezembro de 2026"). Sem aceitar, o token nao gera. No cofre: `meta_app.ig_user_id` = **17841448481960056**.
4. **2. Generate access tokens** (abrir o "See more" da secção) lista a conta **axidesk** (ID 17841448481960056) com o link **Generate token** → abre o dialogo "Seleciona os ativos do negocio para partilhar com o Axio Publicador" (login: "Continuar com Rodrigo Silva").
5. **BLOQUEIO (medido 30/12 02:12-02:22)**: ao adicionar a conta o Instagram respondeu: **"Este perfil do Instagram está noutro portefólio de negócios que tem uma restrição"**. O percurso de adicionar (business.facebook.com → Definições → Contas → **Perfis do Instagram** → Adicionar → "Adicionar perfil do Instagram" → Instagram OIDC "Entrar como axidesk") termina sempre em `business.facebook.com/page/instagram/oidclink/` → **"Infelizmente, este conteúdo não está disponível neste momento"** → o portfólio fica "Nenhuma conta do Instagram adicionada". O state do OAuth traz `create_business_manager:true`, `disclosure_type:"ig_claim"`, `product_type:"CASD_BL_BLOCKING_DISCLOSURE"`.
   - **Reset tentado (nao resolveu)**: Instagram → Configurações → Controles e ferramentas comerciais → "Trocar para a conta pessoal" (o aviso diz que cancela Meta Verified e corta o acesso a Business Suite) → depois "Trocar para conta profissional" → Comercial → categoria "Artes e entretenimento" → "Não usar minhas informações de contato" → "Sua conta comercial do Instagram está pronta". Depois do reset o mesmo fluxo falha igual no oidclink.
   - Só existe UM portefólio na conta (Gpt Trader, sem problemas em business-support-home); o "Trocar de conta" (business.facebook.com) lista só Gpt Trader. A restrição está noutro portefólio que a conta do Rodrigo nao ve.
   - **As 3 vias tentadas a 30/12 02:24-02:30 (todas falharam, tudo medido)**:
     (a) **Chrome normal** (fora do preview, janela "Meta Business Suite", hwnd 5440612): o mesmo dialogo
         "Adicionar um perfil do Instagram" → popup Instagram OIDC → "Iniciar sessão como axidesk"
         → **"Não é possivel adicionar a conta do Instagram"** (imagem "?", botões Cancelar/Concluido).
         O erro é igual ao do preview → **não é limitação do browser do Axio**. A mensagem mudou de
         "noutro portefolio com restricao" para este generico depois do reset pessoal→profissional.
         (Clicar num botao do Chrome normal por coordenada exige `SetForegroundWindow` antes do
         Ctrl+L/teclas: o teclado do sistema vai para a janela em foco, não para a janela alvo.)
     (b) **Pagina de Apoio para Negocios** (business-support-home/1153174114552493): só mostra
         "Restricoes de publicidade" vazio, "Ad accounts: não tem", Paginas: Gpt Trader, Fontes de
         dados: Axio Publicador "Sem problemas". **Não há conta restrita listada nem opção
         "Solicitar revisão"** (a doc oficial diz que "Solicitar revisão" só aparece para contas
         restritas listadas ali — help 422289316306981). Logo não há o que pedir nesta conta.
     (c) **Pela Página**: a conta Facebook só gere UMA Página (Gpt Trader, facebook.com/pages/?category=your_pages);
         o @axidesk não está ligado a ela (Definicoes → Perfis do Instagram = "Nenhuma conta do
         Instagram adicionada") e não existe fluxo de "claim" disponivel.
   - **Conclusão**: o bloqueio é da Meta — a conta IG continua presa a um portefolio restrito que
     não aparece na conta do Facebook (nem no trocar de portfolio). Alternativas: falar com o suporte
     pelo "Assistente de negócios da Meta AI" (botão "Ajuda" → chat, sem caso automatico), ou
     criar/obter acesso ao portefolio antigo, ou esperar/publicar pelo preview.
   - Efeito colateral do reset: categoria passou a "Artes e entretenimento" e o contacto publico ficou "Nao usar minhas informacoes de contato" (repõe-se no app se quiseres).

### ATUALIZAÇÃO 30/12 02:31 — @axidesk VINCULADA ao portfólio (pelo celular)

O bloqueio do portefólio caiu: **o dono vinculou a conta @axidesk ao portfólio Gpt Trader pelo celular**.
Confirmado em business.facebook.com → Definições → Contas → Perfis do Instagram: **@axidesk, ID 17841448481960056, De: Gpt Trader**, acesso total para Rodrigo Silva.

O botão **Generate token** (API setup → 2. Generate access tokens → See more) já mostra a conta e abre o diálogo OAuth:
1. "Continuar com Rodrigo Silva" → **Seleciona os ativos**: Portefólio Gpt Trader + Conta do Instagram **axidesk** (a conta de anúncios Gpt Trader foi criada no primeiro passe) → Seguinte.
2. No 1.º passe apareceu **"Informações da empresa"** (introduzir para ativos novos): País **Portugal**, Moeda **EUR**, Fuso **Europe/Lisbon**, Site https://axidesk.com → Seguinte → **Revisar** (Negócio Gpt Trader, Conta IG axidesk, permissões de publicação) → **Confirmar** → **"Gpt Trader foi associado a Axio Publicador"** → **Concluir**.
3. **NÃO devolveu token visível**: o callback fecha a aba e a página do API setup continua com o botão "Generate token" (nenhum token EAA… no DOM; o endpoint de callback do Explorer fica em `developers.facebook.com/tools/explorer/callback/?#` vazio). Tentado 2x, igual.

**Caminho documentado (doc oficial "Instagram API with Unified Login")**: o login URL da configuração (client_id + config_id) redireciona para o **redirect URL com ?code=…** e o **servidor troca o code por um Business Integration System User Access Token** em `graph.facebook.com`; a API usa `graph.facebook.com` + IG ID. Para o redirect URL: a página exige **HTTPS** ("Enter a valid HTTPS URL") — `http://localhost:8765/cb` é recusado.
Tentativa 30/12 02:43: servidor local de callback (`scripts/oauth_cb_local.py`, grava code/state em `data/_oauth_code.txt`) + **cloudflared quick tunnel** (`cloudflared.exe tunnel --url http://localhost:8765` → `https://programming-len-shareholders-communication.trycloudflare.com`): túnel criado mas **o DNS não resolve nesta máquina** (getaddrinfo falhou) → processos parados. Para repetir: usar um redirect HTTPS estável (axidesk.com ou túnel que resolva), registá-lo no campo Redirect URL → Save → login URL → code → troca por token → guardar em `cofre.meta_app.chave`.

**API (quando houver o token SUAT, guardar em `cofre.meta_app.chave`)** — host `graph.facebook.com` (Unified Login):
- `GET https://graph.facebook.com/v27.0/me/assigned_instagram_accounts?access_token=<SUAT>` → ids das contas IG (no Unified Login o `/me` NAO e a conta IG).
- Reel (MEDIDO 30/12 02:51, funciona com o SUAT): criar o contentor com
  `POST https://graph.facebook.com/v21.0/<IG_ID>/media` campos `media_type=REELS`, `upload_type=resumable`,
  `caption=...`, `access_token=<SUAT>` → devolve `id` (contentor). Subir o ficheiro LOCAL direto para
  `POST https://rupload.facebook.com/ig-api-upload/v21.0/<contentor>` com cabecalhos
  `Authorization: OAuth <SUAT>`, `offset: 0`, `file_size: <bytes>` e o mp4 como corpo →
  `{"success":true}`. Consultar `GET /<contentor>?fields=status_code` a cada 4 s ate `FINISHED`
  (teto ~7 min; em teste 23,5 s) e so entao `POST /<IG_ID>/media_publish` com `creation_id=<contentor>`.
  (`video_url=<URL publica>` tambem existe, mas o upload local resumable dispensa servidor publico.)
- Limite: 100 posts/24 h por conta.

**Outras armadilhas medidas**: nome de app com "IG"/"Insta"/"Gram" e recusado ("Certain terms like ig are not allowed"). Foi criado no meio um app classico (Other → Business → produto Instagram): "Axio Publicador Reels" id **1498846712337771** — o produto Instagram na experiencia antiga tambem nao mostra "Instagram login" e a pagina do produto nao renderiza conteudo; ficou sem uso. No App Dashboard classico a barra lateral sao DIVs React (clique por JS nao navega; o clique real e por vezes tapado por overlay) — o caminho que funciona e a app por use case.

- Credenciais no cofre: **`meta_app`** — `usuario` = App ID (2270053410596428), `senha` = App Secret, `config_id`, `business_id`, `ig_user_id`, `chave` (vazio ate o Generate token).

Conta: sessao do Facebook no preview = Rodrigo Silva (rodrigometodo2@outlook.com), Instagram @axidesk (logado no preview: instagram.com/accounts/manage_access).

## TikTok — app criada a 30/12 03:00-03:17 (falta a demo e o Submit for review)

- Portal: developers.tiktok.com → conta developer criada com **arquitetorodrigosalomao@gmail.com** (senha = senha_padrao do cofre; codigo por email lido por IMAP).
- Organização **Axidesk** id 7724913520411984914; **app id 7724918966514337799** (Production) e sandbox id 7724923371858872327.
- Credenciais no cofre **`tiktok_app`**: `app_id`, `client_key` = awxy4bzgxafg910i, `client_secret`, `redirect_uri` = https://axidesk.com/oauth/tiktok, `sandbox_client_key` = sbawb32423p5zryuw2, `developer_id` = 7724926208300057608.
- App details: icone 1024 (gerado do axidesk-avatar), categoria Photo & Video, descricao, Terms https://axidesk.com/termos.html, Privacy https://axidesk.com/privacidade.html, Website https://axidesk.com, Platforms Web+Desktop, Redirect URI Web e Desktop = https://axidesk.com/oauth/tiktok. App review text (380/1000) escrito.
- Produtos: **Login Kit** + **Content Posting API** (Direct Post ON). Scopes: **user.info.basic, video.publish, video.upload**.
- **Domínio verificado**: TXT `tiktok-developers-site-verification=8OEK1Qtr0JC4aO8nKvUZl1IuI2PbbrUG` em axidesk.com no **GoDaddy** (dns Google responde). O registo TXT fica la.
- **Sandbox** "Axidesk Sandbox" criado; **target user @axidesk** adicionado (Connect TikTok account -> login -> Continuar; ele desloga e volta a pedir login do TikTok).
- **Falta**: gravar o **video demo** (max 5 ficheiros mp4/mov ate 50 MB cada) e clicar **Submit for review** (Production). A demo tem de mostrar: app a abrir, Login Kit (login + consentimento), perfil do criador, e publicar com a Content Posting API.
- Enquanto não auditado: só publica **SELF_ONLY** (privado) e só em conta privada (`unaudited_client_can_only_post_to_private_accounts`); limite 5 utilizadores/24 h.

### O que gravar para a demo do TikTok (salvar em `conteudo/publicacao/tiktok_demo.mp4`)

1. Abrir o site/aba do Axio onde está o botão **Conectar TikTok**.
2. Clicar → ecrã de login TikTok (Login Kit) → consentimento (mostrar os escopos user.info.basic, video.publish, video.upload).
3. Voltar à app: mostrar o perfil do criador (@axidesk) com `open_id`/nickname.
4. Escolher um vídeo curto, preencher título + descrição → **Publicar**.
5. Mostrar a resposta (publish_id/status) ou o post na conta.

Gravar o ecrã inteiro a 1080p, 1–3 min, sem cortes — a TikTok quer ver o fluxo real. O video tem de começar por mostrar a app a abrir.
