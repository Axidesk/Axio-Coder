# tool_gerenciar_memoria

Esta e a descricao completa da ferramenta, tal como estava no prompt antes de
ser encurtada. O que ficou no esquema e o efeito e o formato dos valores; a
prova, o mecanismo e as armadilhas ficam aqui.

## O QUE ELA FAZ, POR INTEIRO

Acessa a memoria persistente (notas de knowledge). acao='escrever' grava/atualiza uma nota, 'ler' devolve o corpo, 'listar' mostra as notas com idade e tamanho (passe 'filtro' - um ou varios termos, um por linha - para filtrar pelo titulo e pelo corpo, em vez de despejar as centenas de notas do acervo inteiro), 'excluir' apaga, e 'diagnostico' mede TUDO o que e injetado no contexto a cada rodada (glossario com alvos ausentes/duplicados, notas com referencias mortas ou redundantes, tamanho do vetor) e, se passar 'query', mede tambem a busca semantica (hits, quantos a dedup removeu, faixa de similaridade). Use 'diagnostico' quando o usuario quiser saber se a memoria esta limpa.
