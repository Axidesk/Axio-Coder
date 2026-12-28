# Como o servidor carrega um NPC e as tres listas

## MECANISMO (fonte de verdade, medido)

1. O `spawn.xml` coloca o NPC pelo NOME.
2. O motor (`Solution/src/npc.cpp`, linha 92) procura `data/npc/<nome que o spawn usa>.xml`.
3. O XML traz `name=` (nome na tela), `script=` (o Lua), `look` (outfit) e `walkinterval`.
4. O Lua traz a logica (quest, condicao, preco especial). Sem logica, `script=` e o `Default.lua` ("NPCs that are made only in XML can use this file as their Lua file").
5. Falas: no XML, em `message_greet`, `keyword_replyN`, `shop_buyable`/`shop_sellable` e os `module_*`. Quando ha quest, o Lua assume e o texto dele ganha.

Duas consequencias praticas:
- O NOME DO ARQUIVO tem de ser igual ao nome que o `spawn.xml` usa. O `name=` de dentro e so a etiqueta bonita (`King Tibianus`, nao `The King`).
- Os spawns de NPC NAO estao no `world.otbm`: o mapa aponta para o `spawn.xml` (atributo 11 do OTBM; o cabecalho do `world.otbm` diz textualmente `spawn.xml`). O `world2-spawn.xml` nao e lido por ninguem (sobra de mundo antigo).
- A POSICAO vive no `<spawn>`, nao no `<npc>`: `<npc x y z>` e offset relativo ao bloco. Ex: `<spawn centerx="33235" centery="32525" centerz="12" radius="5">` + `<npc name="The Crone" x="0" y="0" z="12"/>` -> 33235, 32525, 12. Os 280 NPCs tem x entre -1 e 5, y entre -5 e 4 (273 com x=0). O arquivo tem 7084 blocos `<spawn>` (monstros e NPCs juntos).
- Quem manda no `spawn.xml` e o EDITOR: `iomap_otbm.cpp:1074` grava ao salvar o mapa; `editor.cpp:243` renomeia o antigo para backup. Linha de NPC escrita a mao desaparece no proximo save.
- Arquivo de NPC em falta nao rebenta o servidor: `spawn.cpp:209` faz `Npc* npc = Npc::createNpc(name); if(!npc) continue;` — a entrada e saltada em silencio. Apagar um XML faz o NPC sumir do jogo; a paleta do editor nao o remove.
- O motor nao tem `lookitem`, mas TEM `typeex`: `npc.cpp:271-272` le `<look typeex="N"/>` -> `defaultOutfit.lookTypeEx`; `protocol76.cpp:2585` desenha como item. O `The Cobra.xml` traz `<look typeex="1468"/>` (cobra statue): estatua que fala e um NPC normal, sem item nem action.

## AS TRES LISTAS (censo 2026-10-20)

| lista | o que e | tamanho |
|---|---|---|
| arquivos | `Server/data/npc/*.xml` — o que o servidor carrega | 317 (185 `.lua` em `scripts/`) |
| paleta do editor | `%APPDATA%\Remere's Map Editor\data\740\creatures.xml` — acumulacao de imports; nao prova versao | 332 |
| spawn | `Server/data/world/spawn.xml` — quem esta colocado no mundo | 280 (mais `world2-spawn.xml` 248) |

- Apagar o ARQUIVO faz o NPC sumir do jogo — a entrada continua no `spawn.xml`.
- Apagar da PALETA so limpa a lista do editor.
- Tirar do MAPA exige abrir no RME e salvar.

## CENSO DO DISCO (seccoes 3.1-3.12 do caderno)

- 3.1 Nome de arquivo diferente do `name=` de dentro: 16 casos (king.xml = The King; mirabell.xml = mirrabell; Oldman.xml = Old Man; The Cobra.xml = Cobra; The Queen of the Banshees.xml = ...Banshee; chester/donald/harkath/Oracle duplicados; caixa: frenzy, lynda, mike, william, wyat, Avar Tar, Bo'ques).
- 3.2 Mesmo `name=` em dois arquivos: 4 (Chester Kahs, Donald McRonald, Harkath Bloodblade, The Oracle) — os de 2008 parecem antigos; CONFIRMAR com o utilizador antes de apagar.
- 3.3 Sem `script=`: 2 (Norma e Penny — falas em `<interaction>`).
- 3.4 `script=` apontando para Lua inexistente: 3 (Charles -> barco_porthope.lua [7.5]; Paulie -> bank.lua [7.9]; Test NPC -> test1.lua) — nenhum no mapa.
- 3.5 `script=` com caixa errada: 204 XML, 65 Lua (9 partilhados: Default.lua 111, Runes.lua 8, Evabank.lua 8, Postoffice.lua 7...). Nao quebra no Windows; quebra no Linux.
- 3.6 Luas que nenhum XML usa: 13.
- 3.11 Minhoca (7.5): remover — venda em 13 XML + 2 Lua; limpar drop dos lobos. (A pesca ja funciona sem ela.)
- 3.12 Luas fora do sistema de parametros: 2.
- 3.9 XML que o mapa nao coloca: 28. 3.10 NPC que o mapa chama e o arquivo nao bate: 2.
- 3.13 Indice de versao (a regua que faltava): `npc_metadata.json` do Tales of Tibia, em `gerados/tibia74/baixados/npcs/npc_metadata.json`, 1149 registros, campo `version`. Pista forte, nunca lei: confirmar com fonte antiga.
- 3.16 Cruzamento pelo spawn: 280 colocados. 3.17 Estado do mapa depois do save do utilizador. 3.18 Coordenadas por NPC (campo `coordinates` do indice) — servem para achar o lugar no RME, nao substituem conferencia no mapa.

## PROTOCOLO (as 12 regras da secao 6 do caderno)

1. Nada e apagado, renomeado ou criado sem o utilizador confirmar no map editor.
2. Nada se renomeia em lote — cada par XML/Lua a um a um.
3. Falta de arquivo, XML nao colocado e nome estranho nao sao erro ate prova em contrario (quest/versao).
4. Cada alteracao com fonte anotada no caderno. Sem fonte, nao se mexe.
5. Toda informacao (venda, fala, transcricao, localizacao, outfit) tem de ser da epoca — 7.4 ou antes.
6. Nada de fonte moderna (TibiaBR e afins) para venda, fala ou localizacao.
7. NPC de quest que reune varios (postman) mantem o nome da chamada — nao se cria um arquivo por NPC.
8. Luas de quest que ja funcionam nao se tocam sem necessidade.
9. Quando a paleta e o corte de versao discordarem, MANDA O CORTE.
10. Antes de apagar qualquer arquivo, PERGUNTAR SEMPRE; o corte indica o suspeito, nunca autoriza a remocao.
11. Nao se pede posicao no mapa: quem escreve o `spawn.xml` e o editor; le-se o `spawn.xml` (foi assim que se provou: The Crone ja esta, The Cobra nao). Coordenada sai do indice, nunca da memoria.
12. Onde vai um NPC, nao vai um item: com `<look typeex="N">` ja se desenha como o item — nunca por o item no tile por cima.
