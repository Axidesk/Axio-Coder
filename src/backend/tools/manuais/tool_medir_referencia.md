# tool_medir_referencia

A descricao curta do registo diz o efeito e o formato; esta e a receita completa, que antes ia inteira no prompt a cada chamada.

## O que faz e quando usar

Mede uma imagem de referencia em NUMEROS, antes de modelar: separa o objeto do fundo, da a proporcao (largura/altura), o eixo mais longo, a inclinacao, a largura em cada faixa da altura (o que faz a silhueta), os vazios interiores e ONDE ESTAO AS ZONAS MAIS ACESAS - 'o ponto mais brilhante esta a 60% da altura' e a resposta que faltava para saber a que altura poe os olhos. Tudo em percentagem do proprio objeto, logo serve para comparar imagens de escalas diferentes. Devolve tambem um desenho do diagnostico (contorno, faixas e marcas) para se ver se a medicao acertou - use-o SEMPRE antes de confiar nos numeros, e ele mesmo: se a separacao do fundo falhar, o relato avisa. Medir a referencia antes de modelar poupa rodadas inteiras: modelar por intuicao erra por dezenas de pontos percentuais. Quando a silhueta encosta a moldura (o relato avisa logo no inicio): OLHE para a imagem, diga onde esta o objeto em 'quadro' - a separacao passa a correr DENTRO desse quadro, por corte de grafos, e a forma sai medida (proporcao, largura por faixa, centro); as marcas acesas passam a ser relativas ao objeto, e e delas que saem as proporcoes (a que altura estao os olhos, o centro do rosto) para modelar. Sem quadro, uma imagem sem fundo separavel so da o desenho do diagnostico e as marcas.

