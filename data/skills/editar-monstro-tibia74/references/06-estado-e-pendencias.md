# Estado, lotes e pendencias (medido ate 2026-11-27)

## NUMEROS DO CONJUNTO

- 159 `.mon` da CipSoft em `gerados/tibia74/baixados/monstros/cipsoft/`.
- 108 XML de monstro no servidor (fora o `monsters.xml`, que e indice).
- 107 pares XML/.mon; 52 `.mon` sem XML.
- 22/11: nomenclatura do loot fechada (982 itens, todos com `-- nome`; zero `::`).
- 13 monstros com grito nos dois lados (ver ref. 03).

## O QUE OS LOTES FECHARAM

Trabalho em lotes alfabeticos de 5, cada um com teste no validador (`tool_validar_monstro`) e commit no repo do Tibia74.
- 2026-11-17 a 2026-11-22: lotes de `blue djinn` a `warlock` (relatorio em notas "lote ...", cada uma com o veredicto).
- 2026-11-25/26: lotes `wasp..yeti` e vizinhos (witch, winter wolf, wasp, monk, demon; wolf, yeti, minotaur mage, ghost, deathslicer, wild warrior).
- Ultimos 6 editados (26/11): wild warrior (melee skill 48->46, attack 17->16; defense 12->18), deathslicer (removida immunity paralyze=1), ghost (removida immunity invisible=1), minotaur mage (voz "Learrn tha secrret uf deathhh!" yell=1), yeti (energy angle=30 length=3 no lugar de spread=3), wolf (formatacao do XML).
- Commit que tocou monstros por ultimo: `75994ee3` (27/11) — "Area por angulo no motor, vozes do .mon e o gerados fora do repo".

## O QUE FALTA (censo de 2026-11-18, antes dos ultimos lotes)

130 casos em 108 XML:
- defense 26 (ex: omruc 65 no .mon vs 35 no XML; morguthis 85 vs 25)
- ritmo de magia (interval) 29 (o dobro do original)
- magia de ataque a mais 23 (lich com 5 ataques, o .mon declara 4)
- armor 7 | imunidade 7 | experience 6 | corpse 6 | health 3

Estes campos (`defense`, `armor`, `health`, `experience`) NAO sao cobertos pelo validador — saem na varredura manual, campo a campo, contra o `.mon`.

LOOT, fora a bag (que e estrutura): 43/105 identicos. Piores, por itens a mais + faltando: orshabaal (2 a mais, 33 faltam), thalas (16/7), omruc (13/10), vashresamun (13/7), rahemos (13/6), morguthis (13/6), mahrdis (11/5), gazer (8/3), yeti (7/3), priestess (7/2). "Candy cane" e "coconut" aparecem em quase todos os pharaohs (itens de evento/pos-7.4 enfiados pelo datapack).

STRATEGY: 105 de 105 batem (o 4o peso nao se escreve).

## ARMADILHAS DO PROPRIO CENSO

1. `monsters.xml` e o indice, nao um monstro: `<monster name="Amazon" file="amazon.xml"/>` sem strategy — varrendo a pasta inteira, a primeira entrada sobrescreve o monstro real no dicionario e o censo acusa "sem strategy" (falso positivo da amazon).
2. `illusion.mon` declara `Name = "demon"` e sobrescreve `demon.mon` quando o dicionario e por nome (falso positivo: strategy 100,0,0,0 em vez de 70,10,10,10). O `_ficheiro_do_mon` ja procura pelo nome do FICHEIRO.

## DATAPACK DE REFERENCIA (segunda opiniao)

`gerados/datapacks/avesta1/` (Podkal/Avesta-1, "Avesta 7.4 (OTServ_SVN 0.6.3)", 157 monstros, nomes sem espaco: `elderbeholder.xml`). Comparacao contra o `.mon` nos 105 comuns:

| campo | nosso | avesta |
|---|---|---|
| experience | 97/105 | 102/105 |
| health | 101/105 | 103/105 |
| armor | 97/105 | 103/105 |
| defense | 78/105 | 103/105 |
| race | 94/105 | 91/105 |
| strategy (2 primeiros) | 104/105 | 103/105 |
| loot identico | 25/105 | 14/105 |
| itens a mais | 269 | 419 |

Veredito: o Avesta e melhor nos numeros (defense sobretudo) e pior no loot; nao substitui nada, serve de segunda opiniao campo a campo.

## PENDENTE CONHECIDO

- `demon` tem `coconut (2678)` no XML e nao no Inventory do `.mon`; o corpo 2916 e partilhado com o Orshabaal, logo o video nao decide.
- Confirmar se algum monstro usa ouro em entrada unica (definida por `: N` = 1-em-N e `chance=100/N` por tick).
