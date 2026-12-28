# Converter um .npc real da CipSoft para XML

MEDIDO A 2026-10-10 (27a parte), ao criar o Zebron a partir de `gerados/tibia74/baixados/npcs/cipsoft/*.npc`.

1. `Outfit = (N,h-b-l-f)` -> `<look type="N" head="h" body="b" legs="l" feet="f"/>`. N e looktype de CRIATURA, nao outfit de jogador: 68=vampire (Vladruc), 80=blue djinn (djinns de Ankrahmun), 71=dwarf soldier (Tulf), 73=hero, 131=knight/wild warrior (H.L., Ulrik), 128=stalker/cidadao (Tokel, Hoggle, Zebron), 117=merlkin, 57=monk. O numero entra direto.
2. `Home = [x,y,z]` -> o bloco VAZIO do `spawn.xml` na mesma coordenada; `Radius` do .npc = `radius` desse bloco. Confirmado em 5 NPCs (Vladruc 32976,32079,5; H.L. 32643,32212,7; Ulrik; Tokel; Zebron 32931,32071,9).
3. `GoStrength` existe nos 334 ficheiros (334/334): nao distingue quem anda de quem nao anda; quem nao anda e o que tem 0 (The Cobra). A ligacao GoStrength <-> `walkinterval` continua por medir.
4. Resposta `*` NAO e silencio: e ALIAS/herda a resposta da regra anterior (a cadeia segue para tras enquanto houver `*`). Provado em 3 transcricoes independentes (tibiawiki.com.br, tibia.fandom.com/Transcripts, primibia.com). Ex. Zebron: "rumors"/"swamp"/"amazon" -> `*` depois de "news" = a fala do news; no XML entra como grupo de sinonimos: `news,rumors,swamp,amazon` apontam para o mesmo keyword_replyN. Aplicado tambem a Ulrik, Tokel, Vladruc e H.L.
5. `"a","b"` (palavras entre aspas separadas por virgula) = a FRASE "a b" — keyword com espaco (`snake eye`, `royal army`, `wild warrior`, `do you sell`).
6. Escapar `<` e `>` no XML: `<chuckles>` -> `&lt;chuckles&gt;`.
7. LOJA: `shop_buyable` = o NPC VENDE (keyword "buy <nome>", MESSAGE_BUY); `shop_sellable` = o NPC COMPRA do jogador (keyword "sell <nome>", MESSAGE_SELL). Formato `nome,id,preco;`. H.L. -> `shop_sellable` com 125 itens e `shop_buyable` vazio. Zebron nao tem loja.
8. Os ids sao do NOSSO `items.xml`, resolvidos por NOME — nunca convertendo o `Type=` do GIMUD. Nomes que divergem: `broadsword`=broad sword (2413), `rose armor`=noble armor (2486), `unholy shield`=shield of honour (2517). O keyword tem de ser o nome que o jogador VE no servidor.
9. Saudacao por SEXO nao existe no sistema de XML: para o H.L. ("I don't serve brats. Sod off!" a femininas) foi preciso `scripts/H.L..lua`, partindo do Default.lua + o gancho de foco do `Bozo.lua` (`getPlayerSex(cid)==1` = homem).
10. Estado de conversa (`Topic=`) nao existe no sistema de keywords: para o jogo de dados do Zebron foi preciso `scripts/Zebron.lua` proprio (estado ESCOLHA->APOSTANDO, `math.random(1,6)` ao ACEITAR, `doPlayerAddMoney`/`doPlayerRemoveMoney`). Regra: no estado de aposta, mensagem SEM numero volta ao sistema normal, senao o dialogo fica preso.
11. O `*` ja nao se adivinha: PROVA-SE. As transcricoes vivas da TibiaWiki (.com.br e .fandom) dao a fala real palavra a palavra e servem de juiz quando o 7.4 e o jogo de hoje divergem.

## PROVAR UM SCRIPT DE NPC SEM ABRIR O SERVIDOR

`Server/lua51.dll` e 32 bits e nao carrega no Python do Axio (64 bits). Receita que funciona: `pip install --target <pasta temporaria> lupa` (traz `lupa.lua51`), `from lupa.lua51 import LuaRuntime`, `loadstring` do `modules.lua` (o parser de keywords REAL do servidor) e stubs de `NpcSystem`/`NpcHandler`/`KeywordHandler`/`FocusModule`/`msgcontains`/`getPlayerMoney`/`doPlayerAddMoney`, `doPlayerRemoveMoney`. Depois chamar `onCreatureSay(cid, 1, "texto")` a fingir um jogador. Serviu para provar os 5 XML pelo parser real e o jogo de dados ao centavo.

## COR DO OUTFIT

Tabela de 133 cores e como medir pela imagem da wiki: nota "NPC de Tibia — a cor do outfit (tabela de 133 cores) e como medir pela imagem da wiki".
