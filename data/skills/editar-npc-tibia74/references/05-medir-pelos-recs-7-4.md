# Medir dialogos pelos .rec 7.4 (a verdade da epoca)

Os `.npc` baixados sao 7.5 (posteriores ao corte). Quando a fala precisa ser a de 7.4 e duvida, a prova sao as gravacoes `.rec` de 7.4 (TibiCAM), que guardam o texto real dito no jogo.

## Onde estao e como se leem (medido 2026-12-29)

- Gravacoes: `D:\Dropbox\2 - Startup\0. Backups\Tibia74\2. Utilitarios\OUTROS\TIBIA CAM\TibiCAM\7.4` (928 `.rec`) e `7.3` (361).
- Leitor: `Tools\CPanel\bin\miner.exe` (tibiarc). Sintaxe: `miner.exe <pasta_de_dados> <gravacao.rec> --input-format rec --input-version 7.40 --skip-terrain`. Para varrer rapido juntar `--skip-creature-updates --skip-effects --skip-inventory --skip-player-updates`.
- A saida e JSON: lista de blocos `{Timestamp, Events[]}`. As falas sao os eventos `CreatureSpokeOnMap` / `CreatureSpokeInChannel` / `CreatureSpoke`, com `AuthorName`, `Message` e `Mode`.

## As tres armadilhas (todas medidas)

1. A pasta de dados precisa dos TRES ficheiros: `Tibia.dat`, `Tibia.spr` E `Tibia.pic`. Sem o `.pic` o miner responde `Unrecoverable error (IO failure)`.
2. Caminho com acento quebra o miner (`std::filesystem ... Illegal byte sequence`). Copiar os tres ficheiros de dados e o `.rec` para uma pasta sem acento (ex.: `C:\t74\data` e `C:\t74\x.rec`).
3. `--input-version` no formato X.Y: `7.40`, nunca `740`.

## O que os 7.4 provaram (2026-12-29)

- `Green_Djin_Quest.rec`: Melchior, Baa'leal, Partos, Malor, Yaman, The Orc King, Alesar (`What do you want from me, %N?`, `Did you find the tear of Daraman?`, `Finally.`, `I am already talking to one of you creeps. So shut up until it is your turn, %N.`).
- `Dood goes Djinns.rec`: Gabel. `Dood goes rich!.rec`: Haroun e Nah'bob (o autor sai `Nah'bob` em minusculas).
- `topor.rec`: Gabel. `vamp single.rec`: Umar. `orcfortredskull.rec`: The Orc King.

Textos confirmados palavra a palavra:
- Melchior: `Greetings, %N. I do not see your face, but I can read a thousand things in your voice!` | despedida `Farewell, stranger. May Uman the Wise guide your steps in this treacherous land` | `May the light be with you.` | ocupado `Only one minute more, %N. I shall talk to you at once.` | blocos separados por ` ...`.
- Malor: `Greetings, human %N. My patience with your kind is limited, so speak quickly and choose your words well.` | `Farewell, human. When I have taken my rightful place I shall remember those who served me well. Even if they are only humans.`
- Partos: `Welcome to my little kingdom, %N.` | `Good bye, visit me again. I will be here, promised.`
- Baa'leal: `Each mission and operation is a crucial step towards our victory! ...` | `Well ... All right. You may only be a human, but you do seem to have the right spirit. ...` | `Then go to Carlin and search for him!` | `Hail Malor!` | `Stand down, soldier!`
- Yaman: `My task is to buy and sell supplies. We are dealing with magical equipment like rings, amulets and some special items.` (SEM rods) | `Well, if it isn't a human. Greetings, %N!` | `Goodbye human.`
- Gabel: `Welcome, human %N, to our humble abode.` | `Farewell, stranger. May Uman open your minds and your hearts to Daraman's wisdom!`
- Haroun: `Be greeted, human %N. How can a humble djinn be of service?`
- Nah'bob: `<Sighs> Another customer! I've only just sat down! What is it, %N?`
- Umar: `You allready have the permission to enter Ashta'daramai.` (erro de escrita com dois L, do original) | `Back to work.`
- The Orc King: fala igual ao `.npc` (`Arrrrgh! A dirty paleskin! To me my children! Kill them my guards!`, `Harrrrk! You think you are strong now?...`, `We will meet again.`, ...).

## 7.4 x 7.5: o que NAO existia em 7.4

- 7.4 nao tem rod nem wand de ataque nem worms (pesca). Os `.npc` (7.5) listam: `Yaman`: `rods` (`I'm buying snakebite rods, ...`) e `wands` (`I'm not interested in wands.`) e o `MERCADORIA` com `rods`; `Haroun`: `wands` (`I'm buying wands of vortex, ...`) e `rods` (`I'm not interested in rods.`) e o `MAGIA` com `wands`. Tudo isso foi removido em 2026-12-29.
- `magic light wand` existia em 7.4 (e fonte de luz; Haroun vende por 120 gp) e FICA.


## Varredura dos 928 recs 7.4 (feita a 2026-12-29)

- 928 recs = 743 MB. Com 6 workers (ThreadPoolExecutor) o miner.exe com `--skip-*` varre tudo em ~73 s e da um JSON `{rec: [[autor, mensagem, modo], ...]}`. Guardar em pasta temporaria sem acento (`C:\t74tmp`) e copiar cada rec para `wN.rec` por worker (o miner nao aceita caminho com acento).
- Com esse JSON procura-se quem fala na gravacao: `autor.lower() == nome` (substring pega jogadores com o nome do NPC).
- Os recs 7.4 cobrem: Riddler, Adrenius, Nemal, Oldrak, Avar Tar, Scott, Kevin, Ahmet, Amanda, Bambi/Busty/Blossom Bonecrusher, Baxter, Hugo, Loria, Markwin, Queen Eloise. NAO ha rec com: Bozo, Postoffice, Bezil, Ashtamor, Aldo, Zebron, Brodrosch, Edowir, Kroox.
- Limite de mensagem: o maior texto de NPC nos 928 recs e 232 chars (nenhuma fala passa de 255) — fala maior que isso no 7.4 era repartida em varias mensagens.

## O que NAO e pausa (medido 2026-12-29)

- Os 27 NPCs que tinham ` ...` no texto do Lua nao tinham blocos: o `.npc` 7.5 tem cada uma dessas falas num literal UNICO (0 regras multi-literal; so o Kroox tem 1, e o Lua dele e outro script). O `.rec` prova: Riddler diz "FOOL! Now you're doomed! But well ... So be it! Let's start out..." numa mensagem so. Logo nao se aplica o esquema de tabela — o ` ...` fica dentro da frase.
- O que existe e divergencia de TEXTO: varios scripts dessa lista vieram de fonte mais nova e o Lua "corrigiu" erros do original (Riddler "It's lighter than" x original "Its lighter then"; "my favourite colour" x "your favourite colour"; Adrenius "That fool!/nothing but a hoax/answer to" x "This fool!/nothing than a hoax/answer for"; Nemal "somthing" x "something"; Oldrak "experienced" x "experienenced"; Markwin "poisonous" x "poisenous"). Quando ha `.rec`, ele e a verdade do 7.4 e vence o `.npc` 7.5 (que as vezes ja corrigiu o erro).
- Riddler no 7.4: resposta errada = "WRONG!" (e nao "NO! HAHA! YOU FAILED!"); acerto final = "DAMN YOUUUUUUUUUUUUUUUUUUUUUU!"; cor errada = "WRONG!"; greet = "%N! HEHEHEHE! Another fool! Excellent!"; bye = "HEHEHE! I knew you don't have the stomach."; VANISH = "COWARD! CHICKEN! HEHEHEHE!".
- Varios Lua nao definiam MESSAGE_GREET/FAREWELL: caem no padrao "Welcome, |PLAYERNAME|! I have been expecting you." (FocusModule usa getMessage(MESSAGE_GREET)). Faltava em Scott, Kevin, Riddler, Nemal, Kroox e Oldrak — postos a 2026-12-29.
- Scripts com fonte mais nova (texto longe do .npc 7.5): Scott (rumores das Ice Islands: 22 de 22 textos fora do .npc), Avar Tar (16/17), Bezil (14/14), Amanda (9/9), Ahmet (5/12 longe), Kevin (16/44), Adrenius (6), Edowir (33 longe de 81), Bambi/Busty/Blossom (usam guards-carlin.ndb, que nao foi baixado). Esses precisam reescrita a partir do .npc, e nao ajuste de virgula.
