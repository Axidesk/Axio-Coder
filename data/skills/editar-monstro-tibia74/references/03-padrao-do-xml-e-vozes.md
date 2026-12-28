# Padrao do XML e vozes

MEDIDO E APROVADO PELO DONO A 2026-11-17 (ele corrigiu o elder beholder a mao e mandou aplicar nos outros).

## O padrao do ficheiro (modelo: elder beholder.xml)

Ordem: cabecalho (`# Tibia - graphical Multi-User-Dungeon` / `# MonsterRace File` / `-->`) -> `<monster>` com health/look/targetchange/strategy colados -> linha em branco -> flags -> attacks -> defenses -> immunities -> [summons] -> loot -> **voices POR ULTIMO** -> `</monster>`.

Cada bloco de topo (`flags`, `attacks`, `defenses`, `immunities`, `summons`, `loot`, `voices` e o `</monster>`) tem de ter uma LINHA EM BRANCO antes. health/look/targetchange/strategy NAO levam separacao entre si e o primeiro vem logo abaixo do `<monster>` (sem linha em branco).

O elder beholder do dono usa `'  '` (dois espacos) entre os blocos do meio e linha vazia antes do loot/voices/`</monster>`; os ficheiros que eu escrevi usam linha vazia em todos. A checagem aceita os dois (basta `strip()==''`).

`nameDescription` = `Article` + `Name` do `.mon` (o `.mon` do elf diz `Article = "an"`, logo e "an elf", nao "a elf").

Checagem automatica: `tibia_dados._faltas_de_separacao(texto)` + a ordem das secoes (voices por ultimo) + `nameDescription` vs Article/Name entram no `validar_monstro`. Censo a 2026-11-17: 109 ficheiros no padrao depois de reformatar os 73 que faltavam (comparacao em BYTES com o git, ignorando linhas em branco: 73/73 iguais).

ARMADILHA: 5 ficheiros (`plaguethrower`, `poisonthrower`, `slime summon`, `slime`, `snake`) tem BOM UTF-8 no original — comparar latin-1 contra utf-8 da falso "conteudo alterado" e `ET.fromstring` rebenta com o BOM. Ler com `utf-8-sig` e comparar em BYTES.

## speedchange no motor (monsters.cpp:498-534)

Le `speedchange` (MIN) e `speedchange_max` (MAX), ambos per-mil (divide por 1000 no `setFormulaVars`), clampados a -1000 e trocados se max < min. Sem `speedchange_max` o valor fica FIXO no `speedchange`.
Banshee no projeto: `speedchange="-382" speedchange_max="-818"` = exatamente `Speed(-60, 22, 20)` -> (a+b)*10 = -380, (a-b)*10 = -820.
O datapack 7.4 nao seguia a formula a letra (efreet -650, elder beholder -600, a olho). Onde ela se aplica, aplica-se (efreet -1000/-500, elder beholder -1000/-700, 2026-11-17).

## VOZES — o #W e Grito (corrigido 2026-11-26)

`#Y`, `#y` e `#W` fazem TODOS a mesma coisa: GRITAR. O texto chega LIMPO (sem prefixo) e sai como `MonsterYell`. MEDIDO no `MintwallinWexxy.rec` (7.40), 7 ocorrencias de "Learrn tha secrret uf deathhh!" do minotaur mage.

- prefixo (`#Y`/`#y`/`#W`) -> `<voice sentence="..." yell="1"/>` -> `vb.yellText = true` (monsters.cpp:1238)
- sem prefixo -> sem `yell` -> `vb.yellText = false`
- `yell` e lido como `intValue != 0`: `yell="2"` tambem grita
- texto vai como escrito, sem conversao de caixa (as MAIUSCULAS do `.mon` sao visiveis)
- o que dizia "vai literal" vinha do descompilado 7.7 (`crnonpl.cc:2393`, so conhece `#y`/`#Y`) — a GRAVACAO manda
- a fandom (Chat_Commands) diz que `#w` minusculo e sussurro do JOGADOR — no `.mon` o prefixo e `#W` e o efeito medido e YELL; sussurro de monstro nao existe no motor

Cadeia do yell no motor:
1. `readXMLInteger(tmpNode, "yell", intValue)` -> `vb.yellText = (intValue != 0)` (monsters.cpp:1238)
2. `Monster::onThinkYell(interval)` (monster.cpp:937) — chamado em `onThink` so com o monstro ATIVO (com alvo)
3. `yellTicks += interval` com `interval = EVENT_CREATURE_THINK_INTERVAL = 1000` (creature.h:98, game.cpp:4026); ao atingir `yellSpeedTicks` (o `interval` do `<voices>`) zera e sorteia `yellChance >= random_range(1,100)`
4. `vb.yellText ? SPEAK_MONSTER_YELL : SPEAK_MONSTER_SAY` (monster.cpp:949-953)
5. `Game::internalCreatureSay` (game.cpp:3892): YELL -> `getSpectators(..., 18, 18, 14, 14)` = alcanca 18 tiles; SAY -> so o viewport
6. `Protocol76::AddCreatureSpeak` -> `AddByte(type)`: `SPEAK_MONSTER_SAY = 0x10`, `SPEAK_MONSTER_YELL = 0x11`

## CENSO (2026-11-26)

253 falas de cada lado, 107 pares, 0 divergencias. 51 prefixos nos 159 `.mon` (45 `#Y` + 5 `#y` + 1 `#W`), 23 em monstros que tem par. 13 monstros com grito nos dois lados: banshee 1, behemoth 1, black knight 3, demon 4, dragon 2, dragon lord 2, minotaur mage 1, monk 1, orc berserker 1, orshabaal 4, polar bear 1, vampire 1, war wolf 1. Todos os 107 XML tem par `.mon`; 52 `.mon` sem XML (a afirmacao antiga de "4 XML sem .mon" era FALSA — os 4 throwers tem `.mon`).

## OS 8 QUE ESTAVAM ERRADOS (corrigidos 2026-11-26)

- mummy: XML sem `<voices>` nenhum; o `.mon` tem 6 (passou despercebido porque o teste antigo so corria `if vozes:`)
- orshabaal: tinha as 5 vozes do DEMON copiadas
- monk: as 3 falas eram de outro bicho e vinham com apostrofo na frente (`'Repent heretic!`)
- demon: "Your soul will be mine!" com `yell="0"` e o `.mon` tem `#y`
- pharaohthalas: "Red is my favourite color" -> "Green is my favourite color"
- hunter: "Guess who we're hunting, haha!" nao e nenhuma variante; o `.mon` diz "Guess who we are hunting, hahaha!"
- lich e pharaohmahrdis: so a ordem (indiferente no jogo)

## DEFEITOS DO PROPRIO TESTE (corrigidos em `_comparar_vozes` e no parser de `cabecalho_do_mon`)

1. so aceitava `#Y` maiusculo; 2. so corria dentro de `if vozes:`; 3. nunca acusava TEXTO trocado; 4. nao apanhava fala a MAIS no XML; 5. o parser do `.mon` so conhecia `#[yY]` e partia a frase do mage ao meio (`#W` ficava no texto) — agora `#[yYwW]` e o grupo e descartado.

Prova A/B: com os XML de agora 0 avisos nos 107; o controlo negativo apanha as 6 classes.

ATENCAO: `tool_validar_monstro` corre no BACKEND ja carregado — depois de editar o validador e preciso reiniciar o backend. O custo: `validar_monstro` completo le o `items.xml` a cada monstro (varrer os 107 estourou 180 s); para censo em lote, usar `_comparar_vozes` direto (os 107 em menos de 1 s).
