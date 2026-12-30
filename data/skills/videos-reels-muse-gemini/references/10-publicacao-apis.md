# Publicação por API — estado e passo a passo (medido 30/12 01:25)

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

### Falta (proximos passos)

1. Configurar o **OAuth redirect URI** (aba "API setup with Unified login" ou Settings → Facebook Login) e
   gerar o **access token** da conta Instagram @axidesk (Instagram API with Instagram Login / Business Login):
   `https://www.instagram.com/oauth/authorize` → troca do `code` em `api.instagram.com/oauth/access_token`
   (client_id, client_secret do app, redirect_uri) → token longo (`ig_exchange_token`, 60 dias).
2. Com o token: `GET https://graph.instagram.com/me?fields=id,username` → id da conta;
   publicacao: `POST /<ig-user-id>/media` (image_url/video_url) → `POST /<ig-user-id>/media_publish`.
3. Ferramenta `tool_publicar_instagram` (espelho da `tool_publicar_video`) + aba "Conectores" no Axio.

Conta: sessao do Facebook no preview = Rodrigo Silva (rodrigometodo2@outlook.com), Instagram @axidesk.

## TikTok — pendente de auditoria do app

- Portal: developers.tiktok.com → app → "Submit for review" (grátis, 1 a 2 semanas).
- Escopos: **Content Posting API (Direct Post)** + **Login Kit**.
- Enquanto não auditado: só publica **SELF_ONLY** (privado) e só em conta privada
  (`unaudited_client_can_only_post_to_private_accounts`); limite 5 utilizadores/24 h.
- Pede: nome/ícone do app, descrição, **site com política de privacidade e termos** (axidesk.com),
  e um **vídeo demonstrativo** (gravação de ecrã) do fluxo real.
- Texto da submissão: apresentar como produto (Axio/Axidesk), nunca "script do meu canal".

### O que gravar para a demo do TikTok (salvar em `conteudo/publicacao/tiktok_demo.mp4`)

1. Abrir o site/aba do Axio onde está o botão **Conectar TikTok**.
2. Clicar → ecrã de login TikTok (Login Kit) → consentimento.
3. Voltar à app: mostrar o perfil do criador (@axidesk) com `open_id`/nickname.
4. Escolher um vídeo curto, preencher título + descrição → **Publicar**.
5. Mostrar a resposta (publish_id/status) ou o post na conta.

Gravar o ecrã inteiro a 1080p, 1–3 min, sem cortes — a TikTok quer ver o fluxo real.
