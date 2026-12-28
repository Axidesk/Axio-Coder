# Magias, ritmo, veneno, area por angulo, efeito

## RITMO: o tick do original e 1000 ms (corrigido 2026-11-25)

Duas fontes independentes no disco:
1. Descompilado (`gerados/tibia77-cipsoft/`): `crnonpl.cc` chama `ToDoWait(1000)` em 9 sitios; o LEIA-ME diz "a IA roda de segundo em segundo; o tick e 1000 ms". O `: N` e `rand() % Delay != 0` uma vez por tick -> 1-em-N por segundo.
2. Medicao no video (`tool_analisar_combate`, intervalo mediano entre eventos): warlock (4 magias de dano somando ~1,13 eventos/tick) = 1,1 s; cyclops so melee = 2,0 s; demon = 2,0 s; stone golem = 2,0 s.

CONVERSAO:
- Magias: `chance = 100/N` com `interval="1000"` (cura, dano, etc.)
- Melee: `interval="2000"` FIXO (o ataque corporal 7.4 e a cada 2 s em todas as criaturas)
- Speed (haste/paralise): 50/N com `interval="1000"` (ou 100/N com 2000) — ver a nota 7.7
- Metade dos XML do projeto estao com `interval="2000"` nas magias, logo disparam METADE da taxa. Corrigir monstro a monstro, com `.rec` quando houver.
- O 5o campo do FistFighting NAO e o intervalo (cyclops 2000 e warlock 1100 "batem" por coincidencia; demon tem 1000 e mede 2,0; stone golem 1500 e mede 2,0).

## SPEED / PARALISE (notas de 2026-11-10 a 2026-11-22)

- Hasse usa `2*GoStrength` como base; `speedchange` do `Speed(a,b,c)`: min=(a-b)*10, max=(a+b)*10, duration=c*1000. No nosso motor a duracao vai x10.
- Atualizar a formula: aplicar o fator 2*GoStrength a paralyze estava ERRADO — ver as notas "haste usa 2xGoStrength e paralyze usa a velocidade INTEIRA, com piso em 80" e "Victim=alvo unico e Origin=area no .mon, e a paralisia NAO tem piso 80" (22/11). Ler a nota mais recente antes de mexer em paralyze.
- `speed` do XML e lida direto pelo motor (`monsters.cpp:757`); a conversao 2*GS+80 e convencao nossa.

## VENENO (poisoncondition)

- O `Poison` do `.mon` e dano TOTAL em ticks; o XML le 1-1 (provado no motor 2026-11-24). O motor real (TSkillPoison, descompilado 7.7) decai 5% por tick e o primeiro dano e sorteio; tick de 4 s medido em 01/11.
- Condicao de dano mais forte nao substitui a ativa (defeito de motor corrigido em 01/11: o veneno do ancient scarab nunca chegava).

## CURA E DANO

- `Healing(base,var)` -> cura min/max = base-var..base+var; `Healing:N` -> chance 100/N.
- Dano magico: `Attack(base,var)` da magia no `.mon`; `chance = 100/N` (interval 1000).
- Dano periodico fixo (green djinn, 25 fixo a cada 11 s): ver nota "o dano de energia do green djinn e 25 fixo a cada 11s, e o motor ganhou dano periodico fixo" (21/11) — `duration` no XML nao significa "3 ticks fixos".
- `Strength` em monstro: skillchange min-max, sorteio por lancamento; o debuff do dipthrah funciona, o buff do morguthis e outro mapa (nota de 22/11).

## AREA POR ANGULO (o T do yeti — medido 2026-11-25)

A FORMA DA MAGIA VEM DO `Angle` DO `.mon`, nao do bom senso. O original desenha em `gerados/tibia77-cipsoft/magic.cc:551` (`AngleShapeSpell(TCreature*, int Angle, int Range, ...)`):

```
for(Forward = 1; Forward <= Range; Forward++)
    Left  = -(Forward * Angle) / 90;   // divisao C: trunca para zero
    Right = +(Forward * Angle) / 90;
    for(Across = Left; Across <= Right; Across++)
```

Largura da linha `Forward` = `2 * trunc(Forward*Angulo/90) + 1`. O TERCEIRO numero do `.mon` nao entra na conta (so Angle e Range). Medido:
- `Angle(30, 3, 3)` do yeti -> **1, 1, 3** = T de 5 tiles (haste 2, travessa 3 no fim). Bate com o print do 7.4.
- `Angle(30, 8, x)` do dragao, dragon lord e os 3 faraos que atiram -> 1-1-3-3-3-5-5-5.
- `Angle(0, 8, x)` do demon, lich (duas), orshabaal e warlock -> 1-1-1-1-1-1-1-1 (feixe reto). ANGULO ZERO E VALIDO — o guarda tem de ser `< 0`, nunca `<= 0`.

O gerador antigo `AreaCombat::setupArea(length, spread)` (combat.cpp:1320) comeca cheio no alvo e so ESTREITA ao longe — so produz triangulo ou retangulo, nunca o T. Medido: `length="3" spread="3"` da `3-3-3`; `angle="30" length="3"` da `1-1-3`.

NO XML escreve-se `angle` e `length` (os dois nomes do `.mon` `Angle(angulo, alcance, ...)`). No yeti ficou `<attack name="energy" angle="30" length="3">`.

Motor (2026-11-25, `Solution/src/monsters.cpp`): `montarAreaPorAngulo(angulo, alcance, lista, linhas)` gera a matriz pela formula e `readXMLInteger(node, "angle", ...)` tem prioridade sobre `length`/`spread`; quem nao usa `angle` fica como estava.

ORDEM DAS LINHAS NA MATRIZ (armadilha): a lista e escrita da linha mais LONGE para a mais PERTO, e a do alvo (valor 3 = centro) vai por ULTIMO — `AreaCombat::getList` (combat.cpp:1131) ancora em `targetPos` = tile a FRENTE do bicho. Escrever ao contrario produz o T apontado para tras.

Parser e validador: `_matriz_do_angulo` (src/backend/services/tibia_dados.py) transcreve o mesmo calculo; `_perfil_da_area` le `angle` primeiro; `_perfil_da_shape` transcreve o AngleShapeSpell; `_efeitos_do_mon` acusa a divergencia de area. LIMITE: so confere `Angle`; `Origin`/`Destination` usam circulo (`radius`) e ficam por fazer.
Das 11 magias com `Angle` no datapack, so o YETI estava errado (2026-11-25).

## ORIGEM E ALVO (Victim / Origin)

- `Victim` do `.mon` = alvo UNICO; `Origin` = AREA circulo (`radius`). Terceiro parametro do Victim = efeito grafico que aparece em cima da vitima.
- `Origin(radius, effect)`: no motor, radius 1 = 1 tile, 2 = cruz, 3 = 3x3 (medido 21/11).
- O `Destination` do `.mon` = range do projetil. Projétil: os 4 throwers sao invisiveis no jogo e usam interval 1000; o `tool_ler_rec` agrupa cada projetil pela ORIGEM e mede o intervalo entre tiros (projeteis).

## EFEITO E PROJETIL

- O numero do efeito no `.mon` e 1-BASED: `effect` do XML = numero do `.mon` − 1 (provado em 39 defesas).
- No `.rec` o efeito vem do CLIENTE (id do servidor + 1) e o campo `Blood` do `.mon` ja e a `race` (nota de 26/11).
- Qual tem offset e qual nao no `.mon` (efeito vs projetil): ver a nota "efeito e projetil no .mon — qual tem offset e qual nao, e o lote wasp-yeti" (25/11).

## SUMMON e LoseTarget

- Summon do `.mon`: `chance = 100-N`, o 2o numero e o `maxSummons` — ver a nota "SUMMON do .mon (chance=100-N, maxSummons) e o LoseTarget que NAO se converte" (18/11). Djinn NAO e summonavel.
- `LoseTarget` nao se converte 1:1 para `<targetchange interval chance>` — conferir caso a caso (demon: 10 -> 3000/8).
