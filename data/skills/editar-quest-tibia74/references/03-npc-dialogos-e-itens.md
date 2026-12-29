# NPC de quest, storages, diálogos e itens (o que muda numa quest)

Complementa a skill `editar-npc-tibia74` (carregamento, paleta, corte de versão, converter .npc).

## Storages: os números são os da CipSoft

A quest usa os storages ORIGINAIS (não invenção nossa). Exemplo medido (The Djinn War, EDICAO_NPCS.md §49.4):

| storage | quem usa | significado |
|---|---|---|
| 278 | Melchior, Ubaid, Umar, todos | 0 nada · 1 sabe a palavra · 2 escolheu Marid · 3 escolheu Efreet |
| 280 | Bo'Ques, Fa'hradin | missão 1 do Marid (livro de cozinha) |
| 281 | Fa'hradin, Gabel | missão 2 do Marid (relatório do espião) |
| 282 | Rata'Mari | o espião entrega o relatório (quer queijo) |
| 283 | Gabel, Haroun, Nah'Bob, Orc King | missão 3 do Marid + permissão de loja do Marid |
| 284 | Orc King | a lâmpada já foi entregue |
| 285 | Baa'leal | já conheceu o general |
| 286 | Baa'leal, Partos, Alesar | missões 1 e 2 do Efreet |
| 287 | Alesar, Malor | missão da lágrima (2 = tem a lágrima na mão) |
| 288 | Malor, Alesar, Yaman, Orc King | missão 3 do Efreet + permissão de loja do Efreet |

Os dois lados lêem storages iguais de propósito (o jogador que veio do outro lado é reconhecido).
Antes de inventar storage: procurar o número no projeto — se o `.npc` original cita QuestValue/SetQuestValue, é aquele.

## Diálogos — a fonte

- `.npc` originais da CipSoft: `gerados/tibia74/baixados/npcs/cipsoft/` (334 arquivos). É a fonte primária da fala e do outfit.
- Comparador: `Tools/comparar_npc.py` (por nome: `python Tools/comparar_npc.py <Npc>`; `--itens` confere ids de item).
- Wiki serve para DATAR a versão (campo "Added") e para desempatar, nunca para copiar fala (a wiki descreve o jogo de hoje).
- O `keywords=` do XML responde ANTES do `creatureSayCallback` do Lua: palavra que está no `keywords=` nunca chega ao script (medido no The Orc King).
- O diálogo fala-a-fala do arquivo vai para o Lua; o XML fica só com loja e mensagens padrão (modelo: Haroun, Nah'Bob, Maryza).
- `*` no `.npc` = herda a resposta da regra anterior; `"a","b"` = frase "a b".

## Outfit do NPC da quest

- O `.npc` traz `Outfit (N,h-b-l-f)` → `<look type=N head=h body=b legs=l feet=f>` no XML do NPC.
- Há divergência assumida (Rata'Mari): o arquivo diz `(21,0-0-0-0)`, mas ficaram as cores do rato do próprio servidor para o disfarce funcionar (head 20 body 30 legs 40 feet 50).
- Fonte da paleta e do outfit: ver `editar-npc-tibia74` ref. 03 (paleta do map editor é saco acumulado, não prova versão).

## Tradução de ids de item da CipSoft → nosso items.xml (por NOME)

O `.npc` usa a numeração do servidor da CipSoft; o nosso `items.xml` usa a do cliente. Traduzir sempre pelo `name=`:

| item | id no .npc | id no nosso items.xml |
|---|---|---|
| gemmed lamp | 3231 | 2375 |
| spy report | 3232 | 2345 |
| tear of daraman | 3233 | 2346 |
| cookbook | 3234 | 2347 |
| small sapphire | 3029 | 2146 |
| platinum coin | 3035 | 2152 |
| cheese | 3607 | 2696 |

Prova cruzada: `Create(3035)` com Amount=6 → prêmio Efreet 600 gp = 6 moedas de platina; `Create(3029)` com Amount=3 → 3 small sapphires.

## Itens da The Ancient Tombs (Helmet of the Ancients) — ids já conferidos no items.xml (2026-12-28)

right horn 2337 · left horn 2338 · helmet ornament 2335 · gem holder 2336 · damaged helmet 2339 · helmet piece 2340 · helmet adornment 2341 · helmet of the ancients 2342 e 2343.

## Portas de quest

O action id no mapa é a chave (storage) da porta: ela abre para quem tem a storage ≥ 1 e fecha pelo `closingdoor.lua`; a chave manuseada usa `doSetItemActionId` com o mesmo número. Não se escreve tabela de posições no script genérico da porta.

## Catálogo de storages — `server_storage_keys` (o phpMyAdmin mostra a descrição)

Toda storage nova ou estudada entra na tabela `server_storage_keys` do banco `database`
(`storage_key` int PK, `description` varchar(255), `script_file` varchar(100)) com descrição
curta e objetiva — o que a chave faz e, quando tem estados, o que cada valor significa.
O `database.sql` (dump do projeto) leva a mesma linha: quem importa o dump numa hospedagem
recebe o catálogo junto.

No phpMyAdmin a coluna `player_storage.key` vira link e, ao passar o rato, mostra a descrição.
Isso vem de uma **relação phpMyAdmin-only** (pma), não de FK do InnoDB — FK real exigiria que
toda storage gravada pelo servidor estivesse catalogada e quebraria o INSERT de uma chave nova:
- `phpmyadmin.pma__relation`: master_db=database, master_table=player_storage,
  master_field=key, foreign_db=database, foreign_table=server_storage_keys,
  foreign_field=storage_key. **O master é a tabela que TEM a coluna** (confirmado em
  `libraries/classes/Table.php:updateInternalRelations` do PMA — a direção ao contrário não
  gera o link).
- `phpmyadmin.pma__table_info`: db_name=database, table_name=server_storage_keys,
  display_field=description.
- O índice em `player_storage.key` (`fk_storage_key_description`) já existe desde outubro/2026.
- O PMA corta o tooltip a ~50 caracteres: o essencial vai no começo da descrição.
- O config storage do XAMPP já aponta pmadb `phpmyadmin` (config.inc.php, controluser `pma`):
  basta inserir as duas linhas e recarregar a página do PMA.
- Prova (2026-12-29): GET na página de browse de player_storage devolve
  `class="... relation ..."><a ... title="Djinn War: facção escolhida - 1 sabe o código, 2 M...">278</a>`.

Catalogado a 2026-12-29: 26 chaves — Djinn War 278 (facção), 280-283 (Marid), 285-288 (Efreet),
30278/30279 (aliado), 3058 e 284 (Orc King), 279 (Maryza), 95000 (modo quest), 95001-95013
(bênçãos), 30010 (premium).
