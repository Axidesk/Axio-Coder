# Loot: chance, bag vs corpo, ordem e nomenclatura

ESTADO A 2026-11-22: nomenclatura FECHADA no folder inteiro (108 ficheiros, 982 itens, todos com `-- nome`, zero `<!--` no loot, zero `::`).

## TABELA 2 — .mon -> XML

- chance: `.mon` e por mil -> `chance = por_mil * 100` (MAX_LOOTCHANCE=100000). 800 = 80%.
- countmax: 1:1 (o motor sorteia 1..countmax). `chancemax` e INERTE.
- ouro: entradas SEPARADAS, cada uma com seu sorteio — o NUMERO DE ENTRADAS manda no maximo de pilhas (demon 4 -> ate 4; dragon lord 3 -> ate 3; dragon 2 -> nunca 3).
- id: TypeID do objects.srv -> nome -> id do NOSSO `items.xml`, achado pelo NOME.

## ONDE VAI: BAG ou CORPO (medido em 1289 gravacoes / 29.445 corpos)

- BAG: Weapon, Shield, Bow, Throw, Wand, Torch, aneis COM CARGA (energy ring 23 bag / 0 corpo). Provas: steel shield 243/0, dagger 177/0, knife 181/0, throwing star 124/0, poison dagger 84/0, short sword 670/3, katana 288/5, magic lightwand 264/1, torch 1463/10, fire sword 1/0.
- CORPO: Armor, gold, pedras, runas, livros, amuletos, aneis COMUNS (gold ring 2/0), osso/chifre/ervas. Provas: scale armor 223/0, meat 239/0, small sapphire 22/0.
- FOOD e o UNICO que depende: minotauro/cyclops 100% corpo (meat 239/0); dragon lord ham 183 corpo / 62 saco; demon coconut 20/15. O `.mon` tem UMA entrada; as duas linhas do XML sao APROXIMACAO NOSSA (~7,5% dos corpos de dragon lord saem com ham dos dois lados; o real nunca faz).
- saco vazio nao cai (o motor apaga container sem itens).

## ORDEM DO LOOT (regra do FICHEIRO, nao do ecra; aplicada a 2026-11-20)

1. A bag (id 1987) e a PRIMEIRA linha do `<loot>`.
2. Abaixo: o CORPO em ordem alfabetica CRESCENTE.
3. DENTRO da bag: ordem alfabetica DECRESCENTE.
4. Container dentro da bag (ex: thalas, blue backpack 2002 com ouro) conta como item da bag, ordenado pelo proprio nome; o que traz dentro segue decrescente.
5. Ordena pelo NOME do items.xml COM ESPACOS: `gold ring` vem ANTES de `golden legs` (espaco < letra). Comparar nomes colados inverte a ordem e inventa erro.

Checagem no validador (`tibia_dados._ordem_do_loot`): nomes lidos por `nomes_do_servidor()` (id -> nome com espacos, do `items.xml` do SERVIDOR, 3163 itens). `_nomes_por_id` cola as palavras e da falso positivo. 51 dos 109 estavam fora da regra e foram reordenados (multiconjunto de linhas provado identico).

## NOMENCLATURA DO ITEM (2026-11-22)

O rotulo e `-- nome do item`, sem `<!-- -->` e sem atributo:
`<item id="2406" chance="8000"/> -- short sword`
na bag igual: `<item id="1987" chance="100000"> -- bag`
NUNCA `<!-- short sword -->` nem `-- chain armor :: Arm 6`.

Porque `--` nao quebra: o motor le XML com libxml2; `--` e texto legal fora de tag (proibido so dentro de comentario). O laco do loot salta nos que nao sao `XML_ELEMENT_NODE`; `loadLootContainer` procura `inside` por `xmlStrcmp(name,"inside")` e um no de texto tem name="text".
Validador de id x nome: `tibia_dados._comentarios_do_loot`, contra o `items.xml` do SERVIDOR. Divergencias reais achadas em 22/11: rahemos 2185 dizia "volcanic rod" (e wand of might); warlock 2123 dizia "ring of wishes" (e ring of the sky).
Padrao regex que funcionou (uma passada em 30 ficheiros): `(?m)(<item[^>\\n]*>)\\s*<!--\\s*(.*?)\\s*-->` -> `\\1 -- \\2` — aplicado com `tool_substituir_regex`, nunca por script.

Verificacao depois de cada lote: (1) `tool_validar_sintaxe`; (2) contagem de `<item` e de `<item` com `-- nome` igual antes/depois; (3) `tool_validar_monstro`; (4) `::` no folder inteiro = ZERO.

## AS 4 REGRAS QUE EVITAM REPETIR ERRO

1. UMA entrada do `.mon` = UM sorteio = UM destino. Varias entradas do MESMO item podem cair nos dois lados do MESMO corpo — normal (ouro do demon: 4 entradas, 3 corpo + 1 saco).
2. A bag do monstro e a que esta DENTRO do corpo. A mochila de loot do JOGADOR aberta logo depois NAO e bag do monstro — descartar (defeito que punha 506 tochas em bags de demon).
3. Ouro NUNCA se calibra pelo video (o jogador saqueia) — serve para saber ONDE a pilha cai.
4. Posicao NAO se calibra por "quantas vezes apareceu num sitio" — soma corpo+saco e compara com o numero de entradas do `.mon`.

## OUTRAS ARMADILHAS MEDIDAS

- O `.mon` NAO tem saco: o container e do motor/do `.mon` (bag vs backpack: ver a nota "o container do loot NAO vem do .mon — a bag e do motor" de 22/11).
- O video mede o CORPO ABERTO (pos-saque), nao a morte — o ouro do video subestima sempre.
- Corpo partilhado cega o video: 2916 (demon/orshabaal), 3128 (black knight/hero/hunter/monk/necromancer/stalker/warlock/wild warrior), 3065 (amazon/priestess/valkyrie/witch).
- O `.mon` de 2005 e 7.6-7.7: ha itens de evento/pos-7.4 no datapack ("candy cane", "coconut" nos pharaohs). Lista negra de itens que nao entram (7.5+ e ausentes do items.xml) esta em nota propria.
- O `.mon` erra a vida do wild warrior (Tarsal confirma 91-91) — quando duas fontes independentes concordam contra o `.mon`, elas ganham.
- `worm` nao existe no datapack; nao ha drop de minhoca.
- Ordem do XML que mexe com o loot: a linha do `<loot>` termina com `</loot>`; nada depois do bloco de voices.
