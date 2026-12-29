---
name: editar-quest-tibia74
description: "Faz ou audita quest no Tibia74 (7.4): convenção de actions.xml/movements.xml por cidade, scripts por quest, unique id/action id, keys e baús, NPCs e diálogos. Usar quando for criar, ligar ou revisar quest no servidor Tibia74."
author: Axio Coder
---

Vale só para o projeto Tibia74 (pasta aberta). Convenções do dono + medições de 2026-10-12 e 2026-12-28. Caderno: `gerados/tibia74/planos/EDICAO_NPCS.md` (seções 49-50 = Djinn War; 72-79 = portas de quest) — ler só a seção que a tarefa pede.

Fonte de versão das quests: `tibia.fandom.com/wiki/Updates/7.4` → **New Quests: só 3** — The Ancient Tombs Quest (Helmet of the Ancients), The Djinn War – Efreet Faction (Green Djinn) e The Djinn War – Marid Faction (Blue Djinn). "Green Djinn Quest"/"Blue Djinn Quest" nos sites comunitários são essas duas facções.

## Ordem de ataque

1. Ler as regras de ouro.
2. Dizer em que estágio a quest está: (a) nova (script + XML + mapa + NPC), (b) audit (script órfão, id errado), (c) diálogo de NPC. Abrir o reference da tabela do fim.
3. MEDIR antes de escrever: o script já existe? o unique id / action id já está em uso? o item existe no `items.xml` (pelo nome)? o mapa tem o id no tile?
4. Escrever no padrão do datapack (nunca um molde novo) e registar no XML na seção da cidade, no fim.
5. Validar sintaxe (`tool_validar_sintaxe` nos .lua e .xml) e provar o que der (Python/Lua; o que não der, dizer que ficou por provar).
6. No fim: dizer o que entrou, onde, e o que falta do mapa/editor (o dono confere no editor de mapa).

## Regras de ouro

1. PASTAS (actions): `Server/data/actions/scripts/<Cidade>/<Nome da Quest>/<arquivo>.lua` — SEMPRE pasta com o nome da quest, mesmo com um arquivo só. Cidades (as do actions.xml): Rookgard, Jakundaf Desert, POH, Femor Hills, Thais, Venore, Kazoordoon, Carlin, Ab'Dendriel, Edron, Darashia, Folda, Senja, Ankrahmun.
2. PASTAS (movements): quest CURTA → `movements/scripts/<Cidade>/<nome da quest>.lua` (ex.: `Ankrahmun/Ancient Ruins Tomb.lua`); quest LONGA → pasta própria na raiz de `movements/scripts/` (Banshee, Paradox, Dracronia, Devil Helmet Quest, Isle Of The Kings, Thais Lighthouse Quest, Jakundaf Desert). O que e de ação (recompensa, baú, alavanca, chave) fica em actions; o que e de movimento (teleporte, pedra que some, botão pisado) fica em movements.
3. actions.xml: zona de Quests dividida por `<!-- Cidade -->` (na ordem: Rookgard, Jakundaf Desert, POH, Femor Hills, Thais, Venore, Kazoordoon, Carlin, Ab'Dendriel, Edron, Darashia, Folda, Senja, Ankrahmun). Linha NOVA entra no FIM da seção da cidade. Abaixo ficam as seções gerais (Others Actions Ids, Tools, Others, Watches and Clocks, Decayto Items, Teleports, Foods, Fluids, Keys, Musical Instruments, Make Bread, Doors, Objects) — coisa de quest NÃO entra lá.
4. movements.xml: dentro de `<!-- Quests -->` há um comentário por cidade (POH, Isle Of The Kings, Edron, Ab'Dendriel, Kazordoon, Carlin, Thais, Jakundaf Desert, ...). Linha NOVA entra na seção da cidade. Eventos: `StepIn`, `StepOut`, `AddItem`, `RemoveItem`, `Equip`, `DeEquip`.
5. ANTES de usar um número: procurar o unique id/action id no `actions.xml` E no `movements.xml` (e no mapa) — não pode já existir. Seguir a faixa da cidade (tabela no ref. 01).
6. O QUE É POR ID: `<action uniqueid="N" .../>` (id no item do mapa), `<action actionid="N" .../>` (action id no mapa), `<action itemid="N" .../>` (só quando o script decide pela posição — ex.: `djinn lamp.lua` por itemid 2375/2344, `djinn tear.lua` 1360-1363). Id da PORTA/BAÚ vive no MAPA, não no script. Arquivo genérico (questdoor_closed, closingdoor, onadd_questdoor, key, teleport, switch_tile, decayto_item) NUNCA se mexe por causa de quest.
7. RECOMPENSA: o storage é o PRÓPRIO unique id do baú (`getPlayerStorageValue(cid, uid) == -1` → `setPlayerStorageValue(cid, uid, 1)`). Mensagens: `"You have found a <item>."` / `"The chest is empty."`. Key: `doPlayerAddItem(cid, 2089, 1)` + `doSetItemActionId(item_uid, <id da key>)`; o arquivo leva o id da key no nome (`4501.lua`). Bag: `doAddContainerItem(bag, ...)`; key dentro da bag com `doAddContainerItem(bag, 2089, 1)` e o action id.
8. NADA INVENTADO (regra do dono): recompensa, fala, item, posição, storage — tudo do 7.4 original (`.npc` da CipSoft, mapa, items.xml). Item id pelo NOME no `items.xml`, nunca de memória (ids da CipSoft são de outro cliente: ref. 03).
9. NPC de quest: storages REAIS da CipSoft (ex.: Djinn War: 278, 280-288). O XML/Lua do NPC segue a skill `editar-npc-tibia74`; os `.npc` originais estão em `gerados/tibia74/baixados/npcs/cipsoft` (334). Diálogo transcrito de lá; a wiki serve para datar a versão, nunca para copiar fala.
10. MAPA: medir com `tool_medir_mapa_otbm` — `acao='ponto'` (mostra chão, itens, unique id e teleporte do tile; ex.: medido 32172,31602,10 → item 1740 · unique id 10133), `acao='portas'` (action id das portas), `acao='regiao'` (grade). O `world.otbm` é 7.4, salvo pelo OTAcademy Map Editor 4.1.2.
11. O que não se prova por script (id no mapa, item no editor, NPC colocado) fica dito como PENDENTE PARA O DONO CONFERIR no editor de mapa.
12. Quest que usa as duas pastas leva o NOME DA QUEST nas duas. Recompensa: olhar os exemplos que já existem (Folda é exemplo, não molde).
13. STORAGE KEY NOVA ou estudada → catalogar em `server_storage_keys` (descrição curta com os estados + `script_file`) e repetir a linha no `database.sql`. É a descrição que o phpMyAdmin mostra em tooltip na coluna `key` de `player_storage` (relação pma; receita e armadilhas no ref. 03, seção "Catálogo de storages").

## Quando ler qual ficheiro

| assunto | ficheiro |
|---|---|
| pastas actions/movements, seções de actions.xml e movements.xml, faixas de unique id por cidade | `references/01-convencao-e-xml.md` |
| formato de script: baú/key/bag, action id, storage = unique id, mensagens | `references/02-ids-keys-e-recompensas.md` |
| NPC de quest, storages da CipSoft, diálogos, outfit, ids de item por nome | `references/03-npc-dialogos-e-itens.md` |
| estado das quests do 7.4 (Djinn War feita, Ancient Tombs a fazer) e scripts órfãos medidos | `references/04-estado-quests-7.4.md` |

Os ficheiros são a memória medida. Ler só o que a tarefa pede.
