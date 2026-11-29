# tool_substituir_lote

A descricao curta do registo diz o efeito e o formato; esta e a receita completa, que antes ia inteira no prompt a cada chamada.

## O que faz e quando usar

Aplica VARIAS substituicoes numa so gravacao (um diff e um passo de desfazer por arquivo) - use quando as alteracoes ja foram decididas em conjunto. Cada alteracao vai num bloco, com quebras de linha REAIS: uma linha "<<<<<<< ANTIGO", o trecho exato como esta agora, uma linha "=======", o trecho novo (vazio para apagar) e uma linha ">>>>>>> NOVO"; repita o bloco quantas vezes precisar. Cada trecho antigo tem de ser UNICO no ficheiro e os blocos sao aplicados por ordem; se UM bloco falhar, NADA e gravado NESSE arquivo - e o erro diz quantos blocos JA tinham casado, para nao recalcular tudo. Para APAGAR uma linha inteira, inclua a quebra de linha no fim do trecho antigo (senao fica uma linha vazia no lugar). VARIOS ARQUIVOS: escreva um caminho por linha em "caminho_relativo". A linha "@ <caminho>" ABRE UMA SECCAO: todos os blocos a partir dai, ate ao proximo "@", sao daquele arquivo - uma so linha "@ painel.js" serve para os cinco blocos dele. A linha "@ *" (ou "@ todos") fecha a seccao e faz os blocos seguintes valerem em todos os arquivos que tenham o trecho. Os arquivos sao tratados um a um - o que falhar fica intacto e nao trava os outros - e o relatorio diz o que mudou em cada um.

