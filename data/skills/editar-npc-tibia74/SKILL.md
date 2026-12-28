---
name: editar-npc-tibia74
description: "Edita NPC do Tibia74 fiel ao 7.4: como o servidor carrega, paleta do editor, spawn, corte de versao e conversao do .npc da CipSoft. Usar quando for criar, corrigir ou auditar NPC no servidor Tibia74."
author: Axio Coder
---

MEDIDO de 2026-10-10 a 2026-10-21. Caderno completo: `gerados/tibia74/planos/EDICAO_NPCS.md` (544 KB — ler SO a secao que a tarefa pede).

Fontes originais baixadas em `gerados/tibia74/baixados/npcs/` (`cipsoft` = 334 `.npc`; `npc_metadata.json` = indice de versoes com 1149 registros, campo `version`).

## Ordem de ataque

1. Ler as regras de ouro abaixo.
2. Identificar a LATERAL do trabalho: carregamento/servidor, paleta/editor, corte de versao/censo, ou conversao `.npc` -> XML. Abrir o reference correspondente na tabela do fim.
3. MEDIR antes de mexer: `spawn.xml` diz quem esta colocado; os arquivos dizem o que o servidor carrega; o indice diz a versao (pista forte, nunca lei).
4. Alteracao pequena e um a um — nunca em lote — com a fonte anotada.
5. Antes de pedir/apagar/renomear QUALQUER coisa: confirmar com o utilizador (ele confere no map editor).

## Regras de ouro

1. CORTE: 7.4 — Christmas Update, 14/12/2004 (mais o 7.35 que veio antes). NADA de 7.5 (9/8/2005) para cima. A 7.5 e a fronteira que mais engana (traz a pesca e a minhoca).
2. O arquivo manda no carregamento: o motor procura `data/npc/<nome que o spawn.xml usa>.xml`. O `name=` de dentro e so a etiqueta (`mirabell.xml` traz `mirrabell`; `The Queen of the Banshees.xml` traz sem o "s").
3. TRES listas independentes, nunca confundir: arquivos (`Server/data/npc/*.xml`, 317) | paleta do editor (`%APPDATA%\Remere's Map Editor\data\740\creatures.xml`, 332) | spawn (`Server/data/world/spawn.xml`, 280 colocados).
4. A paleta NAO prova versao nenhuma: e saco acumulado de imports (19 dos 22 pos-7.4 estao la; e nao tem o The Cobra, que E 7.4). A paleta nao mexe no jogo.
5. Quem escreve o `spawn.xml` e o EDITOR ao salvar o mapa: linha de NPC escrita a mao no `spawn.xml` DESAPARECE no proximo save.
6. Posicao de NPC: o `<npc x y>` e OFFSET relativo ao `<spawn centerx centery centerz>` -> posicao absoluta = centerx+x, centery+y.
7. Limpar NPC pos-7.4 (ordem certa): (1) apagar a criatura NO EDITOR; (2) apagar o arquivo `data/npc/X.xml`; (3) so entao tirar o nome da paleta. Tirar da paleta primeiro deixa a criatura invisivel no tile e ela volta a ser gravada no save seguinte.
8. Nada e apagado, renomeado ou criado sem o utilizador confirmar no map editor; NUNCA renomear em lote (ha pares que de proposito nao batem: quests e Lua partilhado).
9. Falas vivem no XML (`message_greet`, `keyword_replyN`, `shop_buyable`/`shop_sellable`, `module_*`); com quest, o Lua ganha. `Default.lua` e legitimo ("NPCs made only in XML") — mesmo assim testa-se caso a caso se o NPC tem transcricao propria no 7.4.
10. Tudo da epoca: venda, fala, transcricao, localizacao, outfit tem de ser 7.4 ou antes. TibiaWiki serve SO para o campo `implemented` ("Added: 7.4"); a pagina descreve o NPC de HOJE — nunca copiar venda/fala direto. TibiaBR e wikis modernas: proibidas como fonte.
11. `script=` com a caixa errada (204 XML, 65 Lua) nao quebra no Windows, mas quebra num servidor Linux; `script=` apontando para Lua inexistente e caso a caso. Arquivo de NPC em falta NAO rebenta o servidor (`spawn.cpp:209` salta a entrada em silencio).
12. NPC com `<look typeex="N">` ja se desenha como o item (`npc.cpp:271-272`): NUNCA por o item no tile por cima (caso da estatua 1468 do Cobra).
13. Normalizar nomes na comparacao: sem espacos, hifens, apostrofos nem underscores (`The_Gate_Keeper` = `The Gatekeeper`) — normalizacao fraca acha que o nome nao existe.
14. Converter `.npc` da CipSoft: Outfit `(N,h-b-l-f)` -> `<look type=N head=h body=b legs=l feet=f>`; ids de item pelo NOME do nosso `items.xml`; `*` = herda a resposta da regra anterior; `"a","b"` = frase "a b"; escapar `< >`.
15. Antes de mexer no Lua: ele e Lua 5.1 do servidor (32 bits) — provar o parser sem abrir o servidor e possivel (ver ref. 02, lupa).

## Quando ler qual ficheiro

| assunto | ficheiro |
|---|---|
| como o servidor carrega, tres listas, censo (caixa, duplicados, Luas, minhoca) | `references/01-carregamento-e-tres-listas.md` |
| converter `.npc` da CipSoft para XML (outfit, lojas, `*`, falas, provar Lua com lupa) | `references/02-converter-npc-cipsoft.md` |
| paleta do map editor: como se le, como se poe, limpar, outfit do editor x do jogo | `references/03-paleta-e-map-editor.md` |
| corte de versao, indice de versoes, censo cruzado (24 a criar, 22 pos-7.4, 21 a remover) e protocolo | `references/04-corte-de-versao-e-censo.md` |

Os ficheiros sao a memoria medida completa. Ler so o que a tarefa pede.
