# Publicação por API — estado e passo a passo (medido 30/12 01:25)

## YouTube — LIGADO e a funcionar

- Ferramenta: `tool_publicar_video` (`acao='conectar' | 'estado' | 'enviar' | 'apagar'`).
- Cliente OAuth "Axio Publicador" no projeto Google Cloud **axio-baa0d** (conta arquitetorodrigosalomao@gmail.com).
- O consentimento foi dado com **contatoaxidesk@gmail.com** → canal **Axidesk** `UCpWDqzx0aRnc0PlajsauuNg`.
- Refresh token guardado em `cofre.youtube_api.chave` (campo `conta` = client_id, `senha` = client_secret).
- Escopos concedidos: `youtube.upload` + `youtube.readonly`. `videos.delete` devolve 403 — apagar pelo Studio.
- Prova: upload privado de 2 s em 4,1 s (`videos.insert` resumable) e `videos.list` a confirmar `privacyStatus: private`.
- Enviar: `tool_publicar_video(acao='enviar', caminho=..., titulo=..., descricao=..., privacidade='public', tags=...)`.

## Instagram — bloqueado no registo de developer da Meta

O que se sabe do caminho (developers.facebook.com → apps):

1. `developers.facebook.com/apps/` redireciona para a home → "Get Started" abre `async/registration/dialog`:
   **Register → Verify account → Contact info → About you**.
2. **Verify account** exige um número de telemóvel **já associado ao perfil Facebook e confirmado**.
   - `+351913130336` estava só no perfil Instagram (axidesk). Foi adicionado ao perfil Facebook
     em Accounts Center (contact_points → Adicionar número → marcar "Rodrigo Silva Facebook" → 2FA por email
     g**************e@gmail.com → código), mas fica **"A aguardar confirmação"**.
   - O SMS de confirmação do Facebook **não chega** a esse telemóvel (confirmado pelo dono).
     `+351911139113` também ficou "A aguardar confirmação".
3. Alternativa documentada nos fóruns oficiais (thread 3364364327045489): adicionar um método de pagamento
   (cartão) em Meta Pay / billing hub e re-tentar o registo em developers.facebook.com.
4. Depois do registo: criar app (tipo Business) → adicionar produto Instagram → pedir
   `instagram_business_basic` + `instagram_business_content_publish` → gerar token longo → cofre.

Conta: sessão do Facebook no preview = Rodrigo Silva (rodrigometodo2@outlook.com), Instagram @axidesk.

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
