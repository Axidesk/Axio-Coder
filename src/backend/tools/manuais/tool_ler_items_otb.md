# tool_ler_items_otb

Esta e a descricao completa da ferramenta, tal como estava no prompt antes de
ser encurtada. O que ficou no esquema e o efeito e o formato dos valores; a
prova, o mecanismo e as armadilhas ficam aqui.

## O QUE ELA FAZ, POR INTEIRO

Le o items.otb (o binario de itens do servidor, NAO o items.xml) e diz, item a item, as flags REAIS: se MOVE, se PEGA, se bloqueia a passagem, e o clientId - o id visual que o cliente desenha. E a resposta a 'porque e que este item nao se move' e a 'o id que eu criei existe mesmo no ficheiro': um item que so exista no items.xml carrega sem as flags do otb e nasce IMOVEL, por mais atributos que tenha no XML. E tambem a resposta a confusao dos sprites repetidos: varios serverIds podem apontar para o mesmo clientId, logo o tooltip do cliente mostra o mesmo numero para todos e NAO distingue um do outro - o que distingue e esta leitura. Com 'items_xml' cruza o nome e o peso (o que o jogador ve ao olhar) e denuncia o item que o XML descreve mas o otb nao conhece. 'sem_mover' lista de uma vez os itens do XML que o otb deixa fixos.
