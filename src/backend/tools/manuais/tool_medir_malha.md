# tool_medir_malha

Esta e a descricao completa da ferramenta, tal como estava no prompt antes de
ser encurtada. O que ficou no esquema e o efeito e o formato dos valores; a
prova, o mecanismo e as armadilhas ficam aqui.

## O QUE ELA FAZ, POR INTEIRO

Le um ficheiro de malha (.obj, .glb, .gltf, .stl, .ply, .3mf, .off) ou uma nuvem de pontos (.splat, ou .ply sem faces de Gaussian Splatting) e diz o que ele E, em numeros MEDIDOS: a caixa por eixo, qual o eixo mais longo, as pecas LIGADAS por arestas (cada pedaco separado, com tamanho, centro, volume e a fatia de faces que ocupa) e os eixos principais (PCA). E o caminho para responder 'o que e isto que aparece aceso?' num modelo desconhecido: um busto humano carregado do three.js tem 15 pecas ligadas, e as 'bolas' que se viam eram os globos oculares - sem esta medicao isso descobre-se a adivinhar por sombra. Com 'rodar' aplica uma rotacao e grava uma copia, medindo antes e depois - e assim que se poe a cara em +Z e o topo em +Y sem recarregar a aplicacao a cada tentativa. Nao confundir com olhar para o modelo: esta ferramenta so mede, quem julga a forma e tool_ver_imagem.
