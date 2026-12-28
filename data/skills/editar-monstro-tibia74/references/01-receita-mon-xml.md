# Receita .mon -> XML (tabelas 1 e 1B)

ESTADO A 2026-11-17. A receita tambem vive dentro das ferramentas (`tibia_dados.RECEITA_DO_MON` entra na descricao de `tool_validar_monstro`). Isto e a memoria; mudar = mudar a constante.

## TABELA 1 — atributos numericos

| .mon | XML | conversao |
|---|---|---|
| HitPoints | health | 1:1 |
| Experience | experience | 1:1 (o video manda quando existe) |
| Armor | defenses armor | 1:1 |
| Defend | defenses defense | 1:1 (a defesa bloqueada sai `defense * skill / 19`, ver abaixo) |
| FistFighting | melee skill/attack | skill, attack 1:1; min/max = Damage(base,var) -> base-var..base+var |
| Poison (melee) | attack poison | 1:1 (dano TOTAL em ticks, ver ref. 04) |
| Healing(base,var) | cura min/max | base-var..base+var |
| Healing:N | cura chance | 100/N, `interval="1000"` |
| GoStrength | speed | 2*GS+80 e CONVENCAO NOSSA (o motor le `speed` direto; ~41 fixadas a olho nao se tocam) |
| Speed(a,b,c) | speedchange / speedchange_max / duration | min=(a-b)*10, max=(a+b)*10 (per-mil, piso -1000), duration=c*1000; sem max fica fixo |
| chance da magia Speed | chance | 50/N com `interval="1000"` (ou 100/N com 2000) |
| outras magias | chance | 100/N com `interval="1000"` |

## A DEFESA (monster.cpp:513)

```
if(mType->defense <= 0) return 0;
skill = meleeSkill do <attack name="melee">;
if(skill <= 0) skill = 42;
return mType->defense * skill / 19;
```

Duas armadilhas: monstro SEM melee usa skill=42 (def 60 bloqueia 132, nao zero); defense<=0 devolve 0 e o ramo do escudo nem corre.
Medido: GS def40/skill80=168 | banshee 65/45=153 | BK 60/88=277 | dragon 38/55=110 | dragon lord 55/70=202 | def30 sem melee=66.

## O MELEE (weapons.cpp:159, chamado em monsters.cpp:418)

```cpp
int32_t Weapons::getMaxMeleeDamage(int32_t attackSkill, int32_t attackValue) {
    return ((int32_t)std::ceil((attackSkill * (attackValue * 0.05)) + (attackValue * 0.5)));
}
```

`sb.minCombatValue = 0; sb.maxCombatValue = -getMaxMeleeDamage(skill, attack);` — sorteio em 0..esse valor. A formula `(5*skill+50)*attack*99/10000` NAO existe no projeto (ashmunrah 150/74 daria 586 e o video mostra 589; a ceil da 592; demon 120/80 -> 520 e video 514).
`getMaxMeleeWeaponDamage` (weapons.cpp:166) e a formula dos JOGADORES — nao confundir.

## MELEE: quando o motor calcula e quando le o XML

`monsters.cpp:415-424`: `if(readXMLInteger(node,"attack",attack)){ if(readXMLInteger(node,"skill",skill)){ ... } }`. So ignora min/max quando a entrada traz `skill`+`attack` JUNTOS. Sem os dois, le min/max direto — por isso `min="-0" max="-800"` do dipthrah funciona e NAO se mexe.

## TABELA 1B — o resto (medido em demon.mon vs demon.xml)

| .mon | XML | conversao |
|---|---|---|
| RaceNumber = 35 + Outfit = (35, 0-0-0-0) | `<look type="35" head body legs feet>` | type = RaceNumber = 1o numero do Outfit; os 4 seguintes head/body/legs/feet |
| Corpse = 4097 | `corpse="2916"` | MESMA traducao do loot: TypeID do objects.srv -> nome -> id do nosso items.xml (2916 = "slain demon") |
| Blood = Fire | `race="fire"` | 1:1 (Blood/Undead/Fire/Energy/Poison) |
| SummonCost = 0 | `manacost="0"` | 1:1 |
| FleeThreshold = 0 | `<flag runonhealth="N"/>` | 1:1 |
| LoseTarget = 10 | `<targetchange interval chance>` | NAO 1:1 — conferir caso a caso (demon: 10 -> interval 3000 chance 8) |
| Strategy = (70, 10, 10, 10) | `<strategy attack="70" defense="10" hurt="10"/>` | 3 primeiros numeros; o 4o e a fatia "sem preferencia" (nao se escreve; soma 100) |
| Summon | `<summon name maxSummons chance>` | chance = 100/N; o 2o numero do Summon e o maximo |
| Talk = {...} | `<voices>` | ultimo bloco do ficheiro (ref. 03) |
| Spells = {...} | `<attacks>` | ref. 04 |

## A ARMADILHA: uma flag do .mon cai em <flags> OU em <immunities>

Demon: Flags = {KickBoxes, KickCreatures, SeeInvisible, Unpushable, NoSummon, NoIllusion, NoConvince, NoBurning, NoPoison, NoEnergy, NoLifeDrain, NoParalyze}

- NoX / UnX -> `<flag ...>`: Unpushable -> pushable="0" | NoSummon -> summonable="0" | NoIllusion -> illusionable="0" | NoConvince -> convinceable="0" | KickBoxes -> canpushitems="1" | KickCreatures -> canpushcreatures="1"
- No<elemento> -> `<immunity ...="1">`: NoBurning -> fire | NoPoison -> poison | NoEnergy -> energy | NoLifeDrain -> lifedrain | NoParalyze -> paralyze
- SeeInvisible nao tem campo no XML.

REGRA: o `.mon` so declara o que e IMUNE — o que nao tem flag fica "0" no XML. (Foi aqui que o dipthrah ficou `immunity physical="1"` sem o `.mon` dizer nada.)
EXCECAO (convencao nossa, nao do .mon): `outfit="1"`, `drunk="1"` e `invisible="1"` existem em 55 monstros do datapack e NAO existem no `.mon`.

## SPEED: o motor nao calcula nada

`monsters.cpp:757` faz `mType->base_speed = intValue;` direto do `speed` do XML (default 200; `monster.cpp:77` copia para baseSpeed). A conversao `2*GS+80` e convencao nossa: 37 monstros divergem dela (demon GS 80 -> 240 pela formula, XML 230). Maiores desvios: morguthis 430 vs 320, orc rider 260 vs 340, gazer 140 vs 240, deathslicer 478 vs 190. NAO se tocam.

## VALIDACAO DO QUE ESTA AQUI

`tool_validar_monstro` cobre ids do loot, chances, melee, cabecalho, ordem das voices, e depois passou a cobrir corpse, race, flags e imunidade. Ao editar, conferir a mao o que a ferramenta nao acusar.
