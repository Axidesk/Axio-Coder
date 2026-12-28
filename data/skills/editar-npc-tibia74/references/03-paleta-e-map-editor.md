# A paleta do map editor (OTAcademy 4.1.2)

O editor esta em `Tools/Map Editor/Editor_x64.exe` — OTAcademy Map Editor 4.1.2, fork do Remere's Map Editor (`github.com/OTAcademy/RME`). Foi ele que gravou o mapa ("Saved with OTAcademy Map Editor 4.1.2", "World of Tibia 7.4", "spawn.xml", "house.xml" no cabecalho do `world.otbm`).

## A LISTA DA PALETA E DO PROPRIO UTILIZADOR

`%APPDATA%\Remere's Map Editor\data\740\creatures.xml` — na versao 740 tem 332 NPCs + 4 monstros (760: 330 + 23).

Como se forma (source/gui.cpp + source/creatures.cpp):
1. O `data/<versao>/creatures.xml` do editor e a lista "oficial" — na 740 tem 151 monstros e ZERO NPCs; em nenhuma das 36 versoes existe um `type="npc"`.
2. Quem traz os NPCs e o `creatures.xml` DO USUARIO (caminho acima): acumula tudo o que ja foi importado, de qualquer epoca.
3. Ao importar um datapack, o nome do NPC e o NOME DO ARQUIVO, nao o `name=` de dentro (`ct->name = nstr(filename.GetName())`, creatures.cpp loadFromOTXML). Daí os erros de caixa na paleta: `mirabell`, `avar tar`, `lynda`, `william`, `wyat`, `Oldman`.
4. Criatura que o mapa coloca e o editor nao conhece entra como missing (`addMissingCreatureType`).

CONSEQUENCIAS:
1. A paleta NAO e prova de que o NPC existe no 7.4: dos 21 NPCs pos-7.4, 19 estao na paleta (Charles, Clark, Clyde, Ferks, Gail, Helor, Myra, Perod, Ray, Tandros, Uso, Ustan, Zaidal, Asima, Sigurd, Ceiron, Rashid, Percybald, Finarfin); e nao tem o The Cobra (que E 7.4).
2. E lista de TRABALHO (o utilizador vai adicionando no editor). O corte de versao e o filtro.
3. Quem manda no que esta colocado e o `spawn.xml`; a paleta pode mentir nos dois sentidos.
4. A paleta esta lida nome por nome (seccao 3.14 do caderno) — nao precisa o utilizador conferir nome por nome.

## ROTINA SEGURA

- A paleta NAO mexe no jogo. So o que esta COLOCADO no mapa (e no `spawn.xml`) existe.
- Apagar um XML nosso NAO tira o nome da paleta; acrescentar um nome a paleta NAO cria NPC no servidor.
- ARMADILHA de quem limpa: tirar um nome da paleta NAO tira do mapa o que ja esta colocado. A criatura fica no tile INVISIVEL (`creature.cpp:68` `Creature::getLookType` devolve Outfit vazio quando o nome nao existe no catalogo; `map_drawer.cpp:1279` sai sem desenhar), mas o nome continua no tile e volta ao `spawn.xml` no save seguinte. Some da vista, nao some do mundo.
- ORDEM CERTA para limpar NPC fora do corte: (1) apagar a criatura NO EDITOR; (2) apagar `data/npc/X.xml`; (3) so entao tirar o nome da paleta.
- O outfit de um NPC no EDITOR vem do `creatures.xml`, nunca do XML do NPC: `ct->outfit` lido de `lookitem`/`looktype`/cores (`creatures.cpp:98`); `map_drawer.cpp:1272` desenha o item quando o `lookitem` esta posto. O `Cobra` precisa de `lookitem="1468"` para aparecer como estatua NO EDITOR; o `typeex="1468"` do XML e o que o faz parecer estatua NO JOGO. Duas pecas, dois mundos.

## COMO UM NPC ENTRA NA PALETA

Arquivo de texto editavel — `%APPDATA%\Remere's Map Editor\data\740\creatures.xml`. Cada NPC e uma linha:

```xml
<creature name="Cobra" type="npc" looktype="0" lookitem="0" lookaddon="0" lookhead="0" lookbody="0" looklegs="0" lookfeet="0" />
```

Para o `Cobra` (NPC de estatua) o `lookitem` nao e o caminho: quem desenha e o `typeex` do XML (`npc.cpp` 271-272) — o editor so precisa do nome para deixar colocar no mapa.

REGRA: a paleta e do utilizador e e o ambiente dele — qualquer edicao nela faz-se com BACKUP do arquivo ao lado e com o editor FECHADO. O caminho natural e sem risco e ele importar o datapack depois de o `Cobra.xml` existir (o import traz o nome do arquivo e o Cobra aparece sozinho).

NOTA DE METODO: ao cruzar nomes entre a paleta e o indice, normalizar a serio — sem espacos, hifens, apostrofos nem underscores (`The_Gate_Keeper` = `The Gatekeeper`). Com normalizacao fraca o nome parece nao existir e o caderno ficou com duas contagens a contradizerem-se ("4 sem ficha" vs "The Gatekeeper e 10.20"). Com a normalizacao certa: 306 dentro do corte, 23 depois, 3 fora do indice.
