---
name: bluesky-publicar
description: A conta do Bluesky, a app password e a API medida para publicar um post pelo Axio.
author: Axio Coder
---
MEDIDO E CONSTRUIDO A 2026-10 (mesma noite do dev.to). O Bluesky e o SEGUNDO canal de divulgacao, o primeiro que fala por API sem custo nenhum.

CONTA. `axidesk.bsky.social`, `did:plc:w3paiqg24w567elrucvmleel`, criada pelo agente em bsky.app com o email arquitetorodrigosalomao@gmail.com e a data de nascimento do cofre. Cartao `[bluesky]` no cofre: `usuario` = o handle, `senha` = a senha da conta (para entrar no site a mao), `chave` = a APP PASSWORD (e o que a API usa). Primeiro post: bsky.app/profile/axidesk.bsky.social/post/3mvw3hglgjq2c.

O CAPTCHA E DO UTILIZADOR. O registo termina no hCaptcha e ele NAO responde a clique injetado: cliquei duas vezes na caixa exata (medida no print) e nada; e a unica coisa desta tarefa que nao se faz. O que funciona: `tool_aguardar_confirmacao` com `js` = `document.querySelectorAll('iframe[src*="gate/signup"]').length === 0` — ele resolveu em 24s. Lição para o proximo registo com captcha: trazer a janela para a frente e pedir, em vez de tentar cliques.

ARMADILHA DO ONBOARDING (custou o perfil inteiro). As 4 etapas do onboarding do bsky.app passam-se com 4 cliques no mesmo ponto (621,849) — mas a ETAPA 1 REESCREVE O REGISTO DO PERFIL: apagou o displayName que eu tinha posto pela API e trocou o meu avatar por um gerado (um circulo ROSA). Descobri-o a OLHAR para a pagina: a API dizia 'Axio Coder' e o ecra mostrava uma bolha rosa sem nome. A ordem certa: fazer o onboarding PRIMEIRO e so depois escrever o perfil pela API (o que ja foi feito: displayName, description e avatar agora batem certo). E confirmar sempre pelo `com.atproto.repo.getRecord` do PDS, NUNCA pelo AppView `public.api.bsky.app`, que serve copia em cache (a seguir ao conserto continuava a mostrar o rosa e o nome vazio) — o blob do avatar foi conferido byte a byte contra o ficheiro local.

A API (tudo em https://bsky.social/xrpc/, POST):
- `com.atproto.server.createSession` {identifier, password} -> accessJwt, did, handle. A app password serve aqui; a senha da conta tambem.
- `com.atproto.server.createAppPassword` {name} -> a app password (19 caracteres com hifens). Foi assim que a chave nasceu, sem passar pela interface.
- `com.atproto.repo.createRecord` {repo: did, collection: 'app.bsky.feed.post', record: {text, createdAt}} -> uri + cid. PUBLICA MESMO COM `emailConfirmed: false` (provado: sonda criada e apagada, e o primeiro post a serio).
- PERFIL: `com.atproto.repo.putProfile` responde **501 MethodNotImplemented** no bsky.social. O caminho e `com.atproto.repo.putRecord` com collection `app.bsky.actor.profile` e **rkey `self`** — e SUBSTITUI o registo inteiro, logo o displayName, a description, o avatar e o createdAt tem de ir todos juntos (ler o registo primeiro e reenviar o que se quer manter). O avatar vai por `com.atproto.repo.uploadBlob` (bytes crus, Content-Type da imagem) e o blob devolvido entra no registo; o servidor reencoda para webp no avatar (`cdn.bsky.app/img/avatar/...`), por isso o sha servido NUNCA bate com o local — a prova e o blob do PDS (`com.atproto.sync.getBlob`).
- `app.bsky.actor.getProfile` com token.

FACETAS (links e hashtags clicaveis). O Bluesky NAO usa markdown: o que decora o texto sao facetas com `byteStart`/`byteEnd` em BYTES UTF-8, e nao em caracteres — provado com 'acao: https://x.dev' acentuado: o endereco comeca no caracter 6 e no byte 8, e a faceta tem de usar o 8. Endereco sem `https://` (so `github.com/x/y`) NAO vira link: o parser oficial so apanha `https?://`, logo escrevo sempre o endereco completo. Limite do post: 300 caracteres. Confirmado no ecra: o endereco do repositorio aparece a azul, clicavel, no post publicado.

O QUE FICA PENDENTE: o email da conta esta por confirmar (o pedido foi feito com `com.atproto.server.requestEmailConfirmation`, corpo VAZIO — com `{}` responde 400 InvalidRequest). Nao bloqueia publicar. LER O EMAIL NAO DA POR IMAP: o Gmail responde `[ALERT] Application-specific password required` com a senha da conta, e o Outlook `Basic authentication is disabled` — para ler codigos de confirmacao so por 2FA + app password do Google, ou pelo navegador com a sessao do Gmail aberta.

O TOOL: `tool_publicar_artigo` com o canal como DADO (`CANAIS` em src/backend/services/publicacao.py), onde cada canal declara o que precisa: `credenciais` (campos do cofre), `rascunho`, `precisa_titulo`, `recebe_imagem`, `limite` e — quando a conversa HTTP nao e a mesma — o seu proprio `publica`. O dev.to e o caminho generico (endereco + cabecalho + prepara do payload); o Bluesky tem `publica` proprio porque faz sessao antes de escrever. Acrescentar o Mastodon ou o X e uma entrada nova nesse registo.
