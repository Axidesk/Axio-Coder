# tool_gerar_modelo

Esta e a descricao completa da ferramenta, tal como estava no prompt antes de
ser encurtada. O que ficou no esquema e o efeito e o formato dos valores; a
prova, o mecanismo e as armadilhas ficam aqui.

## O QUE ELA FAZ, POR INTEIRO

Gera um modelo parametrico do catalogo do projeto e grava-o nos formatos pedidos, medindo cada ficheiro depois de o ler de volta. SEM 'modelo' devolve o catalogo: os modelos disponiveis, as variantes de cada um e todos os parametros com o valor de partida. COM 'modelo' aceita ajustes pontuais em 'parametros' (ex: 'altura_total=32; numero_costelas=24') e devolve, por familia de peca, o volume PREVISTO pela formula e o LIDO de volta do ficheiro gravado - a diferenca entre os dois e a prova de que a geometria saiu certa. 'nivel' escolhe o detalhe: 'estrutural' (o esqueleto que suporta carga e giro, para calculo) ou 'completo' (com pele e estrela, para o modelo visivel). Sem 'destino' grava em gerados/<modelo>/<modelo>.<formato>, criando a pasta se faltar - cada modelo gera dentro da sua propria pasta.
