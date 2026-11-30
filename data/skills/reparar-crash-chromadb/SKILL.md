---
name: reparar-crash-chromadb
description: Repara o crash nativo 0xC0000005 do ChromaDB (SharedSystemClient) sem perder o banco vetorial. Usar quando o backend morrer ao importar ou usar o Chroma.
author: Axio Coder
---
MEDIDO E REESCRITO A 2026-10-04 (o erro de bindings voltou, e desta vez a causa foi REPRODUZIDA na maquina).

SINTOMA (relatado a 2026-10-04): stderr do Flask com
  Flask stderr: No palace found at C:\Users\Rodrigo Salomao/.mempalace/palace: 'RustBindingsAPI' object has no attribute 'bindings'
  Flask stdout: Erro no mempalace: timeout ao acessar banco de memorias | fallback sem wing: timeout ao acessar banco de memorias
A mensagem "No palace found" e MENTIRA do mempalace (except catch-all que loga qualquer falha ao abrir a collection). O palacio estava SAO: 50941 drawers, e um processo novo faz uma busca em menos de 1s.

REPRODUZIDO (nao e teoria): abrir a collection, depois `ChromaBackend._drain_clients()`, e usar a collection que ja se tinha ->
  AttributeError: 'RustBindingsAPI' object has no attribute 'bindings'
E uma busca nova logo a seguir funciona. Ou seja: o erro e uma COLLECTION VIVA a apontar para um System que foi parado por baixo dela, nunca um palacio ausente.

MECANISMO (lido no mempalace 3.10.0 instalado, `mempalace/backends/chroma.py:ChromaBackend._client`): a cada chamada ao client em cache ele compara inode/mtime do chroma.sqlite3; se mudou (tolerancia 0.01s) considera "external writer" e faz `self._drain_clients()` + `_clear_chroma_system_cache()` — fecha TODOS os clients e limpa o registo global do chromadb. Como qualquer ESCRITA nossa no palacio muda o mtime (e o indice de codigo escreve no mesmo chroma.sqlite3, em cada rodada), o dreno dispara sozinho: quem estiver a meio de uma busca fica com a collection morta.
Quem dispara o dreno FORA do memoria_lock e o indice de codigo (`code_index.py:_colecao_codigo` abria o client sem lock) — ele roda no inicio da rodada, ao mesmo tempo que a busca de memoria. Dai o erro aparecer "na primeira interacao".

CORRIGIDO A 2026-10-04:
1. `src/backend/tools/code_index.py:_colecao_codigo` abre o client/collection (e grava a identidade do embedder) DENTRO do memoria_lock: o dreno deixa de poder cair a meio de uma busca.
2. `src/backend/memory/vector.py:descartar_client_do_palace` (novo) descarta os clients do backend e chama `SharedSystemClient.clear_system_cache()`; `buscar_memorias_com_timeout` usa-o quando a falha tem assinatura de client morto (`_falha_do_client`: "bindings"/"closed"/timeout) e tenta UMA vez de novo com o dobro do tempo. Provado em processo novo: erro reproduzido -> cura -> busca com resultados.

HISTORICO: a versao anterior desta nota (2026-09-15 a 2026-09-19) descrevia o mempalace 3.9.x e o nosso patch em `src/backend/memory/mempalace_patch.py:aplicar_patch` (hoje NO-OP, e o mempalace e que faz as migracoes). Com chromadb <=1.5.8 o mesmo bug escalava para crash nativo 0xC0000005 a matar o Flask; com 1.5.9 fica no AttributeError, e o processo sobrevive.

SE AS BUSCAS FALHAREM MESMO (wing/filtro): `mempalace repair` ou tool_gerenciar_banco_vetorial(acao='reparar'). Apagar a pasta do palacio e reconstruir continua a ser a ultima linha.
