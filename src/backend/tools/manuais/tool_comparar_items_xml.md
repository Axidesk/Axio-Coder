# tool_comparar_items_xml

Esta e a descricao completa da ferramenta, tal como estava no prompt antes de
ser encurtada. O que ficou no esquema e o efeito e o formato dos valores; a
prova, o mecanismo e as armadilhas ficam aqui.

## O QUE ELA FAZ, POR INTEIRO

Compara DOIS items.xml item a item (nome, article, peso e descricao) e diz o que difere: e o caminho para manter o Map Editor igual ao servidor, ou para descobrir porque e que um item se chama uma coisa no jogo e outra no editor. O Map Editor (RME) le o items.xml DELE, nao o do servidor, e carrega-o so no arranque - mudar o nome no servidor nao chega ao editor, e recarregar o mapa tambem nao (o .otbm nao guarda nomes). Aceita 'ids' para olhar so alguns itens e devolve, para cada diferenca, o valor de cada lado e de que lado vem a versao (o do editor e a lista do 7.4; o do servidor e o que o jogador le).
