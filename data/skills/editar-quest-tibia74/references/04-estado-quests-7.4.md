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

## MODO QUEST (o painel, chave 95000) — medido 2026-12-29

O painel de controlo (Base de dados → escolher o personagem → ficha, logo depois de "Bless") tem a caixa **Modo quest**. Ligada, grava `player_storage` com `key=95000, value=1` para o personagem. O `Server/data/functions.lua` (carregado por `global.lua` em TODO estado Lua do servidor) troca o `getPlayerStorageValue`: com a chave 95000 ligada, a leitura de QUALQUER outra chave devolve **-1** (como se nada estivesse gravado). Os NPCs de quest voltam a falar como se o personagem nunca tivesse feito nada; da para repetir a missao e as falas quantas vezes quiser, sem apagar storage.

- Exceção: a propria chave 95000 lê sempre o valor real (senao o modo nao se desligava).
- Vale depois de o personagem ENTRAR (o servidor carrega os storages do banco no login) e sai quando se desmarca a caixa (apaga a linha).
- Escritas (`setPlayerStorageValue`) continuam a gravar: quem manda na leitura e o 95000.
- Para provocar o estado "missao feita" e testar o fim da quest, e so desmarcar a caixa e pôr o storage no banco.

### Armadilha medida 2026-12-29: NPC que so fala a quem ja conhece (guard no onCreatureSay)

Com o modo quest ligado o storage `CONHECE` (278) le -1 -> 0, e alguns NPCs cortam o `onCreatureSay` ANTES de passar ao `npcHandler` com `if (npcHandler.focus ~= cid and st(cid, CONHECE) ~= 2) then return true end`. O "hi" nunca chega ao FocusModule e o NPC fica mudo (foi o Malor que o dono viu). A condicao tem de ter `and not emModoQuest(cid)` (funcao global nova em functions.lua, ao lado do override). Corrigido em Malor (== 3), Djema, Haroun e Nah'Bob (== 2). O MESMO vale para quem usa CALLBACK_GREET (`aoCumprimentar`) ou seta `MESSAGE_GREET` condicionado a storage no `onCreatureSay`: Alesar (278=3), Yaman (278=3) e Rata'Mari (281>0) ficavam mudos no modo quest - corrigidos com `or emModoQuest(cid)` no portao e na condicao do setMessage. Bo'Ques, Fa'Hradin e Gabel (`== 2` so trocam a saudacao) cai no texto padrao em modo quest, o que corresponde ao estado inicial.
Baa'leal (VISTO) e The Orc King (3058) atacam o player que fala sem o codigo/conhecer: e o estado inicial de proposito, nao defeito (no Baaleal tem de dizer `djanni'hah`).
Antes de culpar o codigo, confirmar que a chave ficou no banco: `SELECT * FROM player_storage WHERE key=95000;` - tabela vazia = o painel nao gravou.

## Alesar: ele responde DURANTE a quest (medido 2026-12-29)

O `.npc` (7.5) só aceita ADDRESS (`hello$`/`hi$`/`greetings$`/`djanni'hah$`) com `QuestValue(278)=3` (lado Efreet escolhido com o Ubaid); abaixo disso `ADDRESS,! -> Idle`, ou seja ignora por completo. Mas isso é o único portão: depois que o Ubaid grava 278=3, o Alesar atende o jogador o tempo todo (saudação `What do you want from me, %N?` e todas as palavras do `.npc`), e a missão segue 3 ramos por 286/287: `286=3,287=0` -> convite (Topic=2); `287 1..2` -> `Did you find the tear of Daraman?` (Topic=3); `287=3` -> `Don't forget to talk to Malor concerning your next mission.`. Com 286<3 o "mission" não dá resposta (é silêncio, não erro). `baa'leal` só vira convite quando `286=3,287=0`; nos outros estados responde a descrição; `work` só responde com `287=3`. A loja (Topic 10/11) é o único bloqueio de verdade: `QuestValue(288)<3` -> `No chance, human. Malor doesn't want me to trade with strangers.`
Prova no `.rec` 7.4 (`Green_Djin_Quest.rec`): vários jogadores dizem `DJANNI'HAH` -> `What do you want from me, %N?`, `mission` -> `So Baa'leal thinks you are up to do a mission for us? ...`, `yes` -> `All right then, human...` e `bye` -> `Finally.`; e a fila do NPC aparece: `I am already talking to one of you creeps. So shut up until it is your turn, %N.` (BUSY do `.npc`, que o Alesar.lua não tinha em MESSAGE_PLACEDINQUEUE).

