# tool_mapear_loot_mon

Esta e a descricao completa da ferramenta, tal como estava no prompt antes de
ser encurtada. O que ficou no esquema e o efeito e o formato dos valores; a
prova, o mecanismo e as armadilhas ficam aqui.

## O QUE ELA FAZ, POR INTEIRO

Traduz o Inventory de um .mon da CipSoft para o que se escreve no <loot> do XML do monstro: o nome do item (como vem no objects.srv), a quantidade, a chance ja na escala do motor (por_mil*100, o MAX_LOOTCHANCE=100000) e os ids que esse NOME tem no items.xml do SERVIDOR e no do RME 740. Use ANTES de escrever ou de conferir um loot: poupa o cruzamento TypeID->nome->id feito a mao, que erra em tres pontos conhecidos - ler so a PRIMEIRA entrada de ouro (o demon tem QUATRO, e simplificar para uma destroi o loot), casar o .mon pelo campo Name (o illusion.mon declara Name = "demon" e sobrescreve o demon) e aceitar o monsters.xml como se fosse um monstro. Devolve TODAS as entradas, na ordem do ficheiro, com a chance pronta a colar.
