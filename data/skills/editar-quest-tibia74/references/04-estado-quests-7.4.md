# Estado das quests do 7.4 (medido 2026-12-28)

## A lista oficial do 7.4: só 3 quests

`tibia.fandom.com/wiki/Updates/7.4` → **New Quests**:

| quest | status no datapack |
|---|---|
| The Djinn War – Efreet Faction ("Green Djinn") | FEITA (EDICAO_NPCS.md §49, 2026-10-10) |
| The Djinn War – Marid Faction ("Blue Djinn") | FEITA (§50, 2026-10-11) |
| The Ancient Tombs Quest (Helmet of the Ancients) | FALTA ligar — ver abaixo |

Os "Green Djinn Quest"/"Blue Djinn Quest" de listas comunitárias são essas duas facções (mesmos prêmios: 600 gp + gemmed lamp e 3 small sapphires + gemmed lamp).

## The Djinn War — feita nos dois lados

Arquivos: `Ankrahmun/The Djinn War/djinn lamp.lua`, `Efreet Faction/djinn tear.lua`, NPCs `Melchior`, `Ubaid`, `Baaleal`, `Partos`, `Alesar`, `Yaman`, `Orc King`, `Umar`, `Bo'Ques`, `Maryza`, `Fa'Hradin`, `Rata'Mari`, `Gabel`, `Haroun`, `Nah'Bob` + lojas travadas por storage.
Fonte: `EDICAO_NPCS.md` seções 49 e 50 (com o mapa de storages). Ação: `actions.xml` linhas 352-357 (itemid 1360-1363 e 2375/2344).

## The Ancient Tombs Quest (Helmet of the Ancients) — NÃO está ligada

O que existe, órfão (não registado em actions.xml nem em movements.xml):

- `actions/scripts/Ankrahmun/The Ancient Tombs Quest/premio_tumbas.lua` — uids 10044-10050 com os prêmios: right horn 2337, left horn 2338, helmet ornament 2335, gem holder 2336, damaged helmet 2339, helmet piece 2340, helmet adornment 2341; mensagens "You have found a ..." / "The sarcophagus is empty."; storage = unique id.
- `movements/scripts/Ankrahmun/Ancient Ruins Tomb.lua`, `gs tomb.lua`, `Oasis Tomb.lua`, `Peninsula Tomb.lua`, `shadow tomb.lua`, `stone tomb.lua`, `Tarpit Tomb.lua` — teleportes/coin (actionid 50116..50121 nos scripts).
- `items.xml`: helmet of the ancients 2342 e 2343.

Para ligar: (1) conferir no mapa se os uids 10044-10050 estão nos sarcófagos e os actionids 50116-50121 nos tiles (o `tool_medir_mapa_otbm acao='ponto'` mostra unique id e teleporte do tile; a varredura completa do OTBM não fechou); (2) registar cada script no XML, na seção `<!-- Ankrahmun -->` (actions) e `<!-- Thais/Jakundaf... -->` → no movements, dentro de `<!-- Quests -->` criar/usar a seção `<!-- Ankrahmun -->`; (3) o NPC `Arkhothep` (faraó, Ankrahmun) está entre os 24 NPCs a criar (EDICAO_NPCS.md §22: 33151,32842,4) — os outros três de Ankrahmun (Baa'Leal, Malor, Rata'Mari) já existem.

## Outros scripts órfãos encontrados no censo (2026-12-28)

Actions (existem mas não estão no actions.xml):
`Ankrahmun/The Ancient Tombs Quest/premio_tumbas.lua` · `Edron/Barbarian Axe Quest/switch.lua` · `Edron/upgrade/upgrade.lua` (+ "upgrade - Copy.lua") · `Kazordoon/Paradox Tower Quest/paradoxwand.lua` · `Rookgard/sewer grate switch.lua` · `Thais/Battle Axe Quest/battle_axe.lua` · `Thais/Deeper Fibula Quest/3980.lua` · `Thais/Deeper Fibula Quest/fibula_well.lua` · `Venore/Long Sword Quest/wedding ring.lua` · `quest_reward.lua` (raiz).
E a pasta `actions/scripts/Quests 3 (ver se sao melhores)/` (13 scripts de outra base, inclusive 4 "djinn" antigos com uids 8501/8502/8509/8604 e "Azurba"/"Bezaro", prompts de promoção e amazon/beholder) — nada disso está registado; NÃO usar como base sem conferir contra o 7.4.

Movements órfãos:
`Ankrahmun/` (as 7 tumbas, ver acima) · `Dracronia/bridge_exit.lua` · `Isle Of The Kings/restricted_area.lua` · `Paradox/Paradox_Exit.lua`, `Paradox/Paradox_lvl1.lua` · `boh.lua` · `firefield.lua` · `junglemaw.lua` · `searingfire.lua` · `tiles.lua` · `trap1.lua` · `trap2.lua` · `trapdoor.lua` · `traphole.lua`.

## Censo das quests antigas (pré-7.4)

Não há lista oficial no projeto; a referência prática é a lista do `miracle74.com?subtopic=quests` (site comunitário de um servidor 7.4) — marcar como comunitária. Censo pendente quando o dono pedir: cruzar a lista com as pastas de `actions/scripts` (é o que o censo de órfãos acima já alimenta).
