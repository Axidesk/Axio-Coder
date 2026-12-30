# tool_publicar_instagram — Reels no Instagram pela API oficial

Publica um Reels na conta profissional @axidesk pela **Instagram Content Publishing API**
(API setup with Unified login, app "Axio Publicador", graph.facebook.com **v21.0**).

## Credenciais (cofre `meta_app`)

- `chave` = **token** (System-user access token, "Never expira") gerado no console
  developers.facebook.com > app Axio Publicador > API setup with Unified login >
  **Generate access tokens** > axidesk > Generate token.
- `ig_user_id` = `17841448481960056` (conta @axidesk).
- `usuario` = App ID (2270053410596428), `senha` = App Secret.

## Acoes

- `acao='estado'` — le `GET /<IG_ID>?fields=username,followers_count,media_count` e diz
  se o token responde. Rode primeiro quando algo falhar.
- `acao='enviar'` — **publica**: cria contentor REELS (`upload_type=resumable`), sobe o
  ficheiro para `rupload.facebook.com/ig-api-upload/v21.0/<contentor>`, espera
  `status_code=FINISHED` (consulta a cada 4 s, teto 420 s) e chama `/media_publish`.
  Devolve id + permalink.
- `acao='preparar'` — faz tudo menos o `media_publish` (prova o token e o upload sem
  publicar; o contentor vale 24 h e depois expira).

## Armadilhas medidas

- **Upload local NAO usa `video_url`**: a doc diz que `video_url` e obrigatorio, mas o
  contentor com `upload_type=resumable` aceita o ficheiro local direto no
  `rupload.facebook.com` (header `Authorization: OAuth <token>`, `offset: 0`,
  `file_size: <bytes>`, corpo = o mp4).
- O token e de **sistema** (System user) — nao expira, mas se for gerado outro no console
  o antigo deixa de valer: guarde sempre o novo em `meta_app.chave`.
- O botao **Generate token** so apareceu no **Chrome normal** — no Chromium do preview
  nao renderizava.
- Limite: **100 publicacoes por 24 h** por conta (e o `media_publish` que aplica).
- Nao existe `DELETE` de media pela API: para apagar, so pelo app/site do Instagram.
- A legenda e o texto unico do post (nao ha titulo no Instagram). Use a legenda padrao
  da skill `videos-reels-muse-gemini`: `Ep. N — E se você fosse um [bicho]?` + linha em
  branco + factos + `Comenta qual animal eu abro amanhã.` + hashtags.
- Video tem de ser **vertical 9:16** (1080x1920), H.264/AAC, ate 15 min.
