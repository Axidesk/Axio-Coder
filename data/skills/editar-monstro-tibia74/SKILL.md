---
name: editar-monstro-tibia74
description: "Edita monstro do Tibia74 fiel ao .mon da CipSoft: XML, loot, vozes, magias, area e validacao contra gravacoes. Usar quando for corrigir, criar ou auditar monstro no servidor Tibia74."
author: Axio Coder
---

MEDIDO de 2026-10-24 a 2026-11-27 sobre os 159 `.mon` da CipSoft e os 108 XML do servidor.

Fontes de verdade, nesta ordem: `.mon` da CipSoft (`gerados/tibia74/baixados/monstros/cipsoft/`) -> gravacao `.rec` do TibiaCam (`tool_ler_rec`) -> datapack 7.4 (Avesta) -> fandom/TibiaWiki. O `.mon` manda, salvo prova do video em contrario.

## Ordem de ataque

1. Ler as regras de ouro abaixo (todas tem numero medido).
2. Abrir o reference do assunto na tabela do fim ANTES de tocar no XML.
3. Corrigir UM monstro (ou lote alfabetico de 5), validar e so entao seguir.
4. Validar em 4 passos: `tool_validar_sintaxe` -> `tool_validar_monstro` -> censo em lote (`_comparar_vozes` direto) -> `tool_ler_rec` / `tool_analisar_combate` quando houver gravacao.
5. Registrar a decisao na nota de memoria (o estado e o que falta vivem la, nao no XML).

## Regras de ouro

1. PADRAO DO FICHEIRO (aprovado pelo dono): cabecalho `# Tibia - graphical Multi-User-Dungeon` / `# MonsterRace File` / `-->`; `<monster>` com health/look/targetchange/strategy colados; linha em branco antes de CADA bloco de topo: flags -> attacks -> defenses -> immunities -> [summons] -> loot -> **voices por ultimo** -> `</monster>`. `nameDescription` = `Article` + `Name` do `.mon`.
2. LOOT — chance: `por_mil * 100` (teto 100000); `countmax` 1:1; `chancemax` e inerte; cada entrada do `.mon` e UM sorteio com UM destino.
3. LOOT — texto: o rotulo e `-- nome` (sem `<!-- -->` e sem `::`), tirado do `items.xml` do SERVIDOR.
4. LOOT — ordem: bag (1987) primeiro; corpo em ordem alfabetica CRESCENTE; dentro da bag DECRESCENTE; ordena pelo nome COM ESPACOS (`gold ring` antes de `golden legs`).
5. OURO: entra como varias entradas, cada uma com seu sorteio (o numero de entradas manda no maximo de pilhas); NUNCA se calibrar pelo video (o jogador saqueia).
6. BAG vs CORPO: ha regra por categoria (ver reference 02); alimento e o unico que anda dos dois lados por aproximacao.
7. MELEE: com `skill` + `attack` juntos o motor calcula `ceil(skill*(attack*0.05)+attack*0.5)`; sem os dois, le `min`/`max` direto (nao mexer nos que ja usam min/max).
8. DEFESA: `defense * meleeSkill / 19` (skill=42 quando o monstro nao tem melee; defense<=0 devolve 0).
9. VELOCIDADE: `speed` do XML e lida direto pelo motor (`monsters.cpp:757`); a conversao `2*GoStrength+80` e convencao nossa — as ~41 fixadas a olho NAO se tocam. `speedchange` do `Speed(a,b,c)`: min=(a-b)*10, max=(a+b)*10, duration=c*1000; per-mil; piso -1000; sem `speedchange_max` o valor fica fixo.
10. FLAGS/IMUNIDADES: o `.mon` so declara o que e imune — sem flag = "0". `NoX`/`UnX` -> `<flag ...>`; `No<elemento>` -> `<immunity ...>`. `outfit="1"`, `drunk="1"`, `invisible="1"` sao convencao do projeto, nao vem do `.mon`.
11. MAGIAS: chance = `100/N` com `interval="1000"` (o tick do original e 1000 ms); o MELEE e `interval="2000"` fixo. O 5o campo do FistFighting NAO e o intervalo (armadilha provada).
12. AREA: a forma vem do `Angle(angulo, alcance, ...)` do `.mon` e escreve-se `angle` + `length` no XML — o gerador antigo (`length`/`spread`) nao faz o T.
13. VOZES: `#Y`, `#y` e `#W` sao todos GRITO -> `yell="1"` e o texto vai LIMPO (sem prefixo); sem prefixo, sem yell; o motor le `yell != 0`; so fala monstro ativo; yell alcanca 18 tiles.
14. EFEITO no `.mon` e 1-based: `effect` do XML = numero do `.mon` − 1.
15. Nada em massa cego: lote alfabetico de 5, comparando o `.mon` campo a campo. `defense`, `armor`, `health` e `experience` nao sao cobertos pelo validador — saem na varredura manual.

## Quando ler qual ficheiro

| assunto | ficheiro |
|---|---|
| tabelas .mon -> XML (health, experience, defense, melee, speed, flags, imunidades, corpse, race, strategy, summons, LoseTarget) | `references/01-receita-mon-xml.md` |
| loot: chance, countmax, bag vs corpo, ordem, nomenclatura, ouro, armadilhas | `references/02-loot-e-ordem.md` |
| padrao do XML, linhas em branco, `nameDescription`, vozes/yell, BOM | `references/03-padrao-do-xml-e-vozes.md` |
| magias: cura, dano, haste/paralise, veneno, area por angulo, efeito 1-based, ritmo (1000 ms) | `references/04-magias-e-area.md` |
| medir e validar: tool_validar_monstro, tool_mapear_loot_mon, tool_ler_rec, tool_analisar_combate, censo rapido | `references/05-medir-no-rec-e-validar.md` |
| estado e pendencias: o que falta nos 108 XML, lotes, armadilhas do censo, datapack Avesta | `references/06-estado-e-pendencias.md` |

Os ficheiros sao a memoria medida completa (numeros, causas, receitas). Ler so o que a tarefa pede.
