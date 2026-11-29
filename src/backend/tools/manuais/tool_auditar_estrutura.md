# tool_auditar_estrutura

Esta e a descricao completa da ferramenta, tal como estava no prompt antes de
ser encurtada. O que ficou no esquema e o efeito e o formato dos valores; a
prova, o mecanismo e as armadilhas ficam aqui.

## O QUE ELA FAZ, POR INTEIRO

Varredura estrutural do codigo Python, modulo a modulo, com veredito por ficheiro. DEFEITOS: funcao orfa (nunca usada), simbolo privado importado de outro modulo, corpos identicos por AST, nome publico repetido em dois modulos. AVISOS: funcao publica usada so dentro do modulo (candidata a privada), wrapper de <=3 linhas, corpo semelhante com literais diferentes. Inclui o app.py nas referencias, da os totais (modulos, pastas, linhas, caracteres, funcoes, classes) no cabecalho e em cada pasta, e nomeia os modulos de tools/ que sao apoio. Traça ainda o grafo de dependencias entre pastas e marca a DEPENDENCIA INVERTIDA (importar de uma camada acima da propria) — o sinal de peca no modulo errado. Uma subpasta pode ser varrida sozinha sem que isso torne orfa a funcao que so e chamada de outra pasta. Sem 'caminho_relativo' varre src/backend inteiro.
