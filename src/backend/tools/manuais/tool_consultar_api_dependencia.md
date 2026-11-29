# tool_consultar_api_dependencia

Esta e a descricao completa da ferramenta, tal como estava no prompt antes de
ser encurtada. O que ficou no esquema e o efeito e o formato dos valores; a
prova, o mecanismo e as armadilhas ficam aqui.

## O QUE ELA FAZ, POR INTEIRO

Devolve a API de uma dependencia JA INSTALADA, lida do codigo dela no disco - nao do conhecimento do modelo, que envelhece. Num pacote npm devolve o ficheiro de declaracoes (index.d.ts, ou o campo types) e, sem ele, o README; num modulo Python devolve as assinaturas publicas do topo, extraidas por AST. Use ANTES de escrever codigo contra uma biblioteca de terceiros e sempre que a duvida for "que opcoes, metodos ou propriedades isto tem?": e o caminho para parar de inventar nomes de parametros. Passe filtro quando o ficheiro for grande e quiser so as linhas com um termo (ex: workerFactory, fitToItems, Load). Se o termo NAO existir nas declaracoes, a ferramenta procura-o no codigo-fonte do proprio pacote e devolve ficheiro:linha com o trecho a volta - e o caminho para ver COMO uma funcao da biblioteca esta implementada (ex: _OnResize, FitView) sem andar a abrir node_modules a mao.
