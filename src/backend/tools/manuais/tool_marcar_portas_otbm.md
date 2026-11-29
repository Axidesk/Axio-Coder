# tool_marcar_portas_otbm

Esta e a descricao completa da ferramenta, tal como estava no prompt antes de
ser encurtada. O que ficou no esquema e o efeito e o formato dos valores; a
prova, o mecanismo e as armadilhas ficam aqui.

## O QUE ELA FAZ, POR INTEIRO

Escreve o action id (a chave de storage da quest) nos itens de porta de um mapa .otbm, POR POSICAO - e o que se faria a mao no editor de mapa, feito por codigo. E o caminho de raiz de uma porta de quest sem action id: o script da porta le o action id como chave e, sem ele, a porta abre para qualquer um e nao fecha depois de passar. Sem 'aplicar' apenas relata (o action id de cada porta, o que entraria e o que ja la esta); com 'aplicar' grava o mapa, guardando o original na pasta temporaria e conferindo o resultado por nova leitura. Nao toca em nenhum item fora das posicoes pedidas. Uma porta que JA tem action id nao se toca por omissao: para lhe corrigir a chave, 'trocar'=True troca o valor no proprio lugar (mesmo tamanho, sem mexer no resto do mapa).
