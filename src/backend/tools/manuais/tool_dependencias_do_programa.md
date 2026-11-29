# tool_dependencias_do_programa

Esta e a descricao completa da ferramenta, tal como estava no prompt antes de
ser encurtada. O que ficou no esquema e o efeito e o formato dos valores; a
prova, o mecanismo e as armadilhas ficam aqui.

## O QUE ELA FAZ, POR INTEIRO

Diz que bibliotecas um programa do Windows pede e QUAIS FALTAM ao lado dele - a resposta para 'o programa nao arranca' (codigo 0xc0000135), 'faltam ficheiros' ou 'esta biblioteca serve?'. Le a tabela de importacao do proprio ficheiro (PE) sem o executar e sem carregar nada: diz o que ele pede, onde cada biblioteca existe (pasta do programa, System32, SysWOW64, PATH) e o que nao esta em lado nenhum. Com 'funcoes', diz tambem cada funcao pedida e quais dessas a biblioteca nao exporta; com 'filtro', mostra so as funcoes que contem esse texto - e' a resposta a 'este programa importa o FindWindow?'. Diz tambem se o programa arranca como janela ou como consola - e' o que explica a janela de cmd que aparece atras de um programa e que, ao ser fechada, leva o programa com ela.
