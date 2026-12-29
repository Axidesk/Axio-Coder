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

## KEYWORDS DO GIMUD: SEM `$` E SUBSTRING (medido 2026-12-29)

O `.npc` original casa a palavra-chave como SUBSTRING quando ela nao tem `$` no fim: `"pass"` respondia a `passage`. Prova: os transcripts do fandom e do tibia-wiki.net mostram o jogador a escrever `passage` com o Umar e com o Ubaid, e o `.npc` dos dois so lista `"pass"`. No nosso Lua a `palavra(texto, alvo)` exige palavra INTEIRA (`[^%a']alvo[^%a']`), por isso `pass` nao casa com `passage`: acrescentar a palavra que o jogador usa (`pass` e `passage`) e conferir sempre o transcript do fandom contra o `.npc`.

O `$` no fim (`"hello$"`, `"djanni'hah$"`) e que pede match EXATO. Sem `$`, qualquer frase que contenha a palavra dispara a resposta (ex.: `passage`, `passar`, `password`).

## FALAS EM BLOCOS: AS PAUSAS (medido 2026-12-29)

No `.npc`, cada string de uma entrada (separadas por virgula) e um BLOCO dito em separado, com pausa. O `repartirFala` do `npchandler.lua` so divide o texto por `...` quando passa de `NPCHANDLER_FALA_MAX = 400`; texto juntado e sem `...` acaba cortado por frase no limite (`porPedacos`), e texto curto sai todo de uma vez.

Via fiel: `npcHandler:say(tabela)` — o `repartirFala` devolve a tabela como esta e o `onThink` dita um item de cada vez com `esperaDeLeitura` (len/25 s, minimo 2 s); `NPCHANDLER_TALKDELAY` = `TALKDELAY_ONTHINK`. O `parseMessage` NAO aceita tabela (faz `string.find`/`string.gsub`): aplicar a cada item antes do `say`.

Cuidado com o `...` RETORICO dentro de um bloco (`Well ... All right.`, `something... divine`, `why... I`): dividir por `...` no texto e ambiguo. Usar tabela de blocos; so dividir por ` ...` (espaco antes) quando se provou que nenhum bloco tem ` ...` interno — foi o caso do Melchior (0 ocorrencias em 12 falas): 27 insercoes de ` ...` + `blocosDe()` no `dizer`, provado contra o `.npc` bloco a bloco.

## Falas em blocos (pausas do .npc)

No `.npc` cada trecho entre aspas numa entrada e UMA fala: o motor diz um bloco, espera a leitura e so entao diz o proximo. No Lua, o jeito certo e guardar a fala como TABELA de blocos (exatamente os trechos entre aspas do `.npc`) e mandar a tabela para `npcHandler:say(tabela)`:

```lua
local function dizer(cid, texto)
	local info = {[TAG_PLAYERNAME] = getPlayerName(cid)}
	if (type(texto) == "table") then
		local partes = {}
		for i = 1, #texto do
			partes[i] = npcHandler:parseMessage(texto[i], info)
		end
		npcHandler:say(partes)
		return
	end
	npcHandler:say(npcHandler:parseMessage(texto, info))
end
```

- `NpcHandler:say` aceita tabela e entrega um bloco de cada vez com pausa de leitura (~len/25 s, minimo 2 s). Com texto solto, ele so reparte quando passa de 400 chars e corta no `...` - o que parte `Well ...` retorico no meio de um bloco (erro).
- NUNCA repartir por `...` no Lua: `Well ... All right.` e `Well perhaps ... three.` sao `...` retoricos DENTRO de um bloco unico do `.npc`; apenas o fim de cada trecho entre aspas e fronteira de pausa.
- Ao converter um NPC, copiar um bloco por item da tabela (ver Baa'leal.lua e Alesar.lua, 2026-12-29). NPCs de versoes anteriores costumam ter os blocos colados numa string so (` ... `), que so pausa acima de 400 chars.

## REPARTIR POR " ..." AUTOMATICAMENTE (medido 2026-12-29)

Quando o .npc tem os blocos do reply separados por aspas e o Lua ja juntou tudo numa string com " ... " entre os blocos, a conversao mais barata e so no `dizer`: uma funcao `blocosDe(texto)` que parte em cada " ..." (string.find(texto, " %.%.%.", pos), incluindo os tres pontos no fim do bloco anterior) e chama `npcHandler:say(tabela)` com o resultado - igual ao Melchior.

Medido nos 10 NPCs da Djinn War (Fa'Hradin, Gabel, Haroun, Bo'Ques, Nah'Bob, Yaman, Ubaid, Rata'Mari, Partos, Umar): 89 de 90 replies multibloco dividem EXATAMENTE em blocos iguais aos do .npc por esse separador. O unico caso que falha e o `djinn` do Bo'Ques, que tem " ..." retorico dentro de um bloco ("Vandals and trogo ...trogli ... and cavemen"); esse e se converteu a mao para tabela `{ "bloco1", "bloco2" }` no FALAS e o `dizer` aceita tabela (type(texto) == "table").

Regra: antes de aplicar, provar com um script que dividir cada reply do .npc por " ..." devolve a lista de blocos; o que falhar vai a mao para tabela.

## ACENTO NA FALA: O CLIENTE 7.4 E CP1252 (medido 2026-12-29)

O `.npc` da CipSoft e LATIN-1/CP1252 (no `boques.npc` o `Scarabée` tem UM byte 0xE9). O cliente 7.4 tambem: o texto vai CRU do Lua para o `AddString` do `protocol76.cpp` (AddCreatureSpeak, ~linha 2514) - nenhuma conversao de encoding. Escrever o acento em UTF-8 no Lua manda DOIS bytes (`C3 A9`) e o cliente mostra `Ã©`: foi o que apareceu no Bo'Ques (`His favourite dish is ScarabÃ©e au Vin...`) e o texto ainda saiu com um espaco comido (`withonions`).

Via certa, e o ficheiro fica em ASCII puro: escape DECIMAL do Lua. `Scarab\233e` manda um byte 0xE9, igual ao `.npc` original. Provado com lupa: `lua.eval("'Scarab\\233e'")` = byte 0xE9 (o lupa nem consegue decodificar como UTF-8, o que confirma que e 1 byte so).

Tabela util: é=233, ã=227, ç=231, á=225, í=237, ó=243, ú=250, ê=234, ô=244, õ=245, à=224, â=226. Regra: fala com acento -> ler o byte no `.npc` (0xE9 etc.), escrever `\NNN` no Lua e conferir que o script nao tem nenhum byte > 127 (varrer com Python: `[b for b in raw if b > 127]`).

## `npcHandler:onGreet(cid)` DIRETO NAO RENOVA `talkStart` (medido 2026-12-29)

Sintoma (Baa'leal): o `DJANNI'HAH` de abertura respondia "You know the code human! ..." e no instante seguinte vinha "Stand down, soldier!" (MESSAGE_FAREWELL) e o foco caia — o jogador tinha de falar de novo.

Causa: `talkStart` e renovado em `NpcHandler:onCreatureSay` (depois do keywordHandler ou do callback), nao em `greet()`. Quem chama `npcHandler:onGreet(cid)` DIRETO do proprio `onCreatureSay` (Baa'leal e The Orc King) nunca passa por la -> `talkStart = 0` -> o `onThink` seguinte faz `os.time() - talkStart > idleTime` e chama `unGreet()` (despedida + `releaseFocus`) antes de o jogador dizer mais nada.

Correcao (2026-12-29, no `Server/data/npc/scripts/lib/npchandler.lua:greet`): `self.talkStart = os.time()` antes de `self:changeFocus(cid)`. Fica coberto qualquer script que use `onGreet` direto; o caminho normal (keywordHandler -> FocusModule.onGreet) continua igual. Prova em lupa: Baa'leal com 278=3 diz o CODIGO, mantem foco, aceita `mission`, e aos 31 s sem falar diz "Stand down, soldier!" e solta o foco (comportamento certo).

Os `.rec` 7.4 confirmam o fluxo: o jogador diz `DJANNI'HAH` -> "You know the code human! Very well then... What do you want, X?" -> em seguida `mission` -> "Each mission and operation is a crucial step..." -> `yes` -> texto da missao; e ao cumprimentar de novo (com 278=3) sai "You are still alive, X? Well, what do you want?".
