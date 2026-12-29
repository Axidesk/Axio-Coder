# Convenção de pastas e XML (medido 2026-12-28 no datapack)

## actions — onde vive o quê

`Server/data/actions/scripts/<Cidade>/<Nome da Quest>/arquivo.lua`

- `Carlin/The Queen of the Banshees Quest/` (11 arquivos)
- `Edron/The Annihilator Quest/` (`annihilator_lever.lua`, `annihilator_chest.lua`)
- `Ankrahmun/The Djinn War/` (`djinn lamp.lua` + `Efreet Faction/djinn tear.lua`)
- `Ankrahmun/The Ancient Tombs Quest/` (`premio_tumbas.lua`)
- Quest com um arquivo só também tem pasta: `Darashia/Medusa Shield Quest/reward.lua`

O que vive aqui: recompensa, chave, baú, alavanca, item de quest (a "parte de ação").

## movements — onde vive o quê

`Server/data/movements/scripts/...` com regra DIFERENTE:

- Quest CURTA (poucos arquivos): pasta da CIDADE, nome da quest no arquivo — `Ankrahmun/Ancient Ruins Tomb.lua`, `Ankrahmun/gs tomb.lua`, `Ankrahmun/Oasis Tomb.lua`, `Ankrahmun/Peninsula Tomb.lua`, `Ankrahmun/Tarpit Tomb.lua`, `Ankrahmun/shadow tomb.lua`, `Ankrahmun/stone tomb.lua`, `Jakundaf Desert/4 teleports.lua`.
- Quest LONGA (muitas mecânicas): pasta própria na RAIZ — `Banshee/` (12), `Paradox/` (7), `Dracronia/` (3), `Devil Helmet Quest/`, `Isle Of The Kings/`, `Thais Lighthouse Quest/`, `Jakundaf Desert/`.
- Histórico (2026-10-12): na dúvida, espelhar a pasta que a quest já tem em actions; depois o dono confere.

O que vive aqui: teleporte, pedra que some, botão pisado, mecanismo de mover.

## Genéricos — nunca entram numa quest

`actions/scripts/doors/questdoor_closed.lua`, `movements/scripts/closingdoor.lua`, `onadd_questdoor.lua`, `onadd_lockeddoor.lua`, `onadd_gateofexp.lua`, `key.lua`, `teleport.lua`, `switch_tile.lua`, `decayto_item.lua` — registados por itemid, servem o jogo todo. A chave de uma porta de quest NÃO se põe no script: põe-se no ACTION ID da porta, no mapa.

## actions.xml — estrutura

```
<!-- ========================================Quests ========================================-->
<!-- Rookgard -->
<action uniqueid="2000" script="Rookgard/banana.lua"/>
...
<!-- Jakundaf Desert -->
<!-- POH -->
<!-- Femor Hills -->
<!-- Thais -->
<!-- Venore -->
<!-- Kazoordoon  -->
<!-- Carlin -->
<!-- Ab'Dendriel -->
<!-- Edron -->
<!-- Darashia  -->
<!-- Folda  -->
<!-- Senja  -->
<!-- Ankrahmun -->
<action itemid="1360" script="Ankrahmun/The Djinn War/Efreet Faction/djinn tear.lua"/>
<action itemid="2375" script="Ankrahmun/The Djinn War/djinn lamp.lua"/>
<!-- Others Actions Ids-->
<!-- Tools --> ... <!-- Objects -->
```

- O caminho do `script=` começa pela CIDADE (relativo a `actions/scripts/`).
- As seções gerais são por tipo (Tools, Others, Watches and Clocks, Decayto Items, Teleports, Foods, Fluids, Keys, Musical Instruments, Make Bread, Doors, Objects) — NÃO USAR para quest.
- Linha nova: no FIM da seção da cidade, depois da última da cidade.

## movements.xml — estrutura

```
<movements>
        <movevent event="StepIn" itemid="293" script="pitfall.lua" />
    <!-- Quests -->
    <!-- POH -->
        <movevent event="StepIn" uniqueid="10112" script="remove stalagmites.lua"/>
        <movevent event="StepOut" uniqueid="10112" script="remove stalagmites.lua"/>
    <!-- Isle Of The Kings -->
    <!-- Edron -->
        <movevent event="RemoveItem" actionid="45020" tileitem="1" script="move parchment.lua"/>
    <!-- Ab'Dendriel -->
    <!-- Kazordoon -->
    <!-- Carlin -->
    <!-- Thais -->
    <!-- Jakundaf Desert -->
    <!-- Force Direction -->
    <!-- Amulets --> <!-- Boots --> <!-- Campfires --> <!-- Fields --> <!-- Rings --> <!-- Doors --> ...
    <!-- Switch Tiles --> <!-- Traps --> <!-- Set Towns -->
</movements>
```

- O `script=` é relativo a `movements/scripts/`; há linhas com `/` no início (`/look/force_direction.lua`) e nomes com espaço (`move parchment.lua`) — copiar o formato que já está lá.
- Linha nova entra na seção da cidade dentro de `<!-- Quests -->`.
- Mesmo unique id pode ter duas linhas (StepIn + StepOut): ver `remove stalagmites.lua`, `remove grate.lua`, `wall_remove.lua`.

## Faixas de unique id medidas (actions.xml, 2026-12-28)

| cidade | unique ids usados |
|---|---|
| Rookgard | 2000-3033 |
| Jakundaf Desert | 3300-3405 · 4055 · 8890 · 10103-10121 |
| POH | 10105-10118 |
| Femor Hills | 15065-15066 |
| Thais | 3650 · 4001-4049 · 10061 |
| Venore | 4492-4512 |
| Kazoordoon | 7999-8028 |
| Carlin | 6005 · 8998-9032 |
| Ab'Dendriel | 9500-9513 |
| Edron | 1015-1020 · 9999-10032 |
| Darashia | 10100-10101 · 10139-10140 |
| Folda | 10133-10135 |
| Senja | 10136-10138 |
| Ankrahmun | por itemid: 1360-1363, 2344, 2375 |

A faixa é só uma pista — a regra é: o número NÃO pode aparecer já em `actions.xml` nem em `movements.xml` (nem no mapa). Procurar antes de escolher (`tool_pesquisar_no_projeto`).

## Ordem dos arquivos da quest

Cada arquivo leva no topo um comentário com a posição do objeto no mapa, quando conhecida:
`-- Done {x = 32172, y = 31602, z = 10} - falta descobrir porta` (modelo `Folda/4501.lua`).
