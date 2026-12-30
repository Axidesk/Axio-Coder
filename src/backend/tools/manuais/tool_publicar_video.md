# tool_publicar_video

Publica video no YouTube pela **API oficial (YouTube Data API v3)** — o caminho profissional,
gratuito e sem abrir o Studio no navegador. Por enquanto so o YouTube esta ligado; Instagram
(precisa app Meta + login Facebook) e TikTok (API publica so depois de auditoria) ficam pelo
preview.

## O que esta montado (medido a 30/12)

- Projeto Google Cloud **axio-baa0d** (conta arquitetorodrigosalomao@gmail.com).
- API **YouTube Data API v3** ativada (30/12).
- Cliente OAuth 2.0 **"Axio Publicador"** (App para computador): client_id e client_secret
  guardados no cofre em `youtube_api` (`conta` = client_id, `senha` = client_secret).
- Escopos no ecra de consentimento: `youtube.upload` + `youtube.readonly`
  (confidenciais — o app esta em Producao mas NAO verificado: aparece o aviso
  "Google nao verificou este app" → "Avancar" → marcar as permissoes → "Continuar").
- O **canal @Axidesk** vive na conta contatoaxidesk@gmail.com — e essa a conta a escolher no
  consentimento (nao a arquitetorodrigosalomao). O refresh token fica em `youtube_api.chave`.
- Quota: `videos.insert` tem balde proprio (~100 envios/dia desde jun/2026); 6 videos/dia
  sobra. Cada tentativa falhada tambem consome quota — nao repetir envio sem corrigir o erro.

## Acoes

- `acao='estado'` → diz se o cliente OAuth existe, se ha refresh token e o nome do canal
  autorizado (le `channels.list mine=true`).
- `acao='conectar'` → sobe um servidor local em 127.0.0.1:<porta> e devolve a **URL do
  consentimento**. Abrir essa URL no preview (numa aba nova; pode usar `tool_operar_preview
  acao='carregar' alvo=<url>`). A pagina final "Pronto!" grava o refresh token no cofre.
  O consentimento tem de ser feito **uma vez por conta** (o refresh token nao expira: o app
  esta em Producao, nao em Testing).
- `acao='enviar'` → `caminho` (mp4), `titulo` (<=100), `descricao`, `privacidade`
  (`private` padrao | `unlisted` | `public`), `tags` (virgula). Devolve o id e o link
  `https://youtu.be/<id>`. Enviar `private` primeiro e conferir; `public` so quando for para
  sair. `notifySubscribers` vai `false` (nao avisa seguidores).
- `acao='apagar'` → `video_id`. ATENCAO (medido a 30/12): com os escopos que o console
  deixou aprovar (`youtube.upload` + `youtube.readonly`) a API recusa `videos.delete` com 403
  "insufficient authentication scopes" — o escopo `youtube` completo NAO apareceu na tabela de
  Acesso a dados do projeto axio-baa0d. Para limpar um video de teste apague pelo Studio:
  abrir `https://studio.youtube.com/video/<id>/edit` -> `#overflow-menu-button` -> "Excluir" ->
  marcar a caixa "Entendo..." -> "Excluir para sempre". (Provado a 30/12 no video de teste.)

## Armadilhas

- O titulo/descricao que forem no `enviar` sao os que ficam; o Studio continua a servir para
  editar depois (inclusive legenda automatica: definir Idioma do video = Portugues (Brasil)
  no Studio; o YouTube gera as legendas sozinho).
- YouTube **Shorts**: so aceita vertical/quadrado; um 1920x1080 vira video normal — o
  formato padrao e vertical 9:16.
- `private` nao aparece para o publico; para conferir use `estado`/o link — o envio
  devolve id mesmo quando privado.
- A conta Google usada no consentimento tem de ser a dona do canal (@Axidesk /
  contatoaxidesk@gmail.com). Se for outra, o envio vai para o canal dessa conta.
- O servidor OAuth local morre quando o backend reinicia; se a URL expirar (alguns minutos),
  chame `conectar` outra vez.
- O refresh token vive no cofre (`youtube_api.chave`) — NUNCA escrever no codigo nem no chat.

## Limites das outras plataformas (para nao prometer)

- Instagram: Content Publishing API exige conta profissional + app Meta (login de Facebook
  do dono) com `instagram_business_basic` + `instagram_business_content_publish`; midia pode
  ir por upload resumivel (rupload.facebook.com) ou URL publica. Falta o app Meta.
- TikTok: Content Posting API so publica publico depois de auditoria do app; sem auditoria,
  tudo sai privado (SELF_ONLY). Ate la o TikTok fica pelo preview (Studio).
