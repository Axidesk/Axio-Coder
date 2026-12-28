# Medir e validar (ferramentas do Axio e gravacoes .rec)

## AS FERRAMENTAS (backend do Axio, ja registadas)

- `tool_validar_monstro`: confere o XML contra o `.mon`, o `items.xml` e o motor — loot (ids, chances, nomes), melee, flags, race, summon, LoseTarget, strategy, cabecalho, ordem das voices, imune a fisico. Aceita lista de monstros, um por linha; vazio devolve o CENSO DA OUTFIT. LEIA O MANUAL antes.
- `tool_mapear_loot_mon`: traduz o `Inventory` do `.mon` para `<loot>` (nome, quantidade, chance na escala do motor, id do servidor e do RME).
- `tool_ler_rec`: le uma gravacao `.rec` do TibiaCam — `varrer` (procura um monstro em TODAS as gravacoes), `loot` (corpo e saco), `dano`, `velocidade`, `raca`, `projeteis`, `area`, `grupo`, `texto`, `terreno`.
- `tool_analisar_combate`: mede dano/minuto, acerto, bloqueio, cura e liquido; `comparar_com` poe dois lado a lado.
- `tool_comparar_items_xml`: comparar dois items.xml (servidor x RME).

## A RECEITA DA LEITURA (ordem de validacao)

1. `tool_validar_monstro` (ids, chances, melee, cabecalho, ordem)
2. `tool_ler_rec(varrer=X, loot=X)` — todas as gravacoes, com o sitio do item
3. `tool_ler_rec(gravacao=Y, loot=X)` — corpo a corpo
4. `.mon` -> video -> datapack 7.4 -> wiki

## ARMADILHAS DO .rec (medidas)

- O `.rec` atribui dano por QUEDA DE VIDA e mede a velocidade real pela serie `CreatureSpeedUpdated`.
- O numero colorido do dano e do CLIENTE (efeito = id do servidor + 1).
- `varrer`+`loot` somava corpos de outro monstro em silencio — a ferramenta passou a mostrar a reparticao por corpo.
- O loot somado traz decoracao do cenario (cot, counter, pool, wall lamp, teddy bear, picture, wall mirror) — ignorar. A numeracao de itens muda entre 7.3 e 7.4.
- O video mostra o CORPO ABERTO (pos-saque): o ouro do video subestima sempre. Corpo partilhado (2916, 3128, 3065) cega o video para loot.
- `xp_do_video` precisa casar o salto de exp com a morte da criatura (nota de 17/11).
- O leitor `.rec` do Axio e a receita embutida (`gravacoes.RECEITA_DA_LEITURA`).
- Indice de gravacoes: `data/indice_recs.json` (1289 .rec, 928 de 7.4 — estado 16/11).

## CUSTO E ARMADILHAS DO PROPRIO TESTE

- `tool_validar_monstro` completo le o `items.xml` por monstro: varrer os 107 estourou 180 s. Para censo em lote usar `_comparar_vozes` direto (le so o `.mon` e o texto do XML; 107 em menos de 1 s).
- `tool_validar_monstro` corre no BACKEND carregado: depois de editar o validador (codigo do Axio), REINICIAR o backend, senao mede-se o codigo antigo.
- Os scripts de varredura propria devem usar `_ficheiro_do_mon` (procura pelo nome do FICHEIRO primeiro): `monsters.xml` e indice e `illusion.mon` declara `Name = "demon"` — dicionario por nome sobrescreve o demon real.
- Teste que nao falha com defeito injetado nao prova nada (a checagem de ordem do loot passou calada quando o regex veio com barras duplicadas).

## ARMADILHAS DOS DADOS

- O `.mon` da CipSoft sao de 2005 (7.6-7.7), nao existe 7.4 vazado.
- O `.rec` da race: o efeito vem do cliente (id do servidor + 1); o campo Blood do `.mon` ja e a race.
- A distribuicao das magias do `.mon` usa `: N` = 1 em N por segundo (regra provada no descompilado, 04/11).
- `RaceNumber` do `.mon` = `look type` (1o numero do Outfit).
- `Outfit` do `.mon` -> `<look type head body legs feet>`; a cor do outfit em NPC/monstro vive numa tabela de 133 cores medida na wiki.
