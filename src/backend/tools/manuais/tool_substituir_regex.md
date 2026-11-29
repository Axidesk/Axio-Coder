# tool_substituir_regex

Esta e a descricao completa da ferramenta, tal como estava no prompt antes de
ser encurtada. O que ficou no esquema e o efeito e o formato dos valores; a
prova, o mecanismo e as armadilhas ficam aqui.

## O QUE ELA FAZ, POR INTEIRO

Aplica uma EXPRESSAO REGULAR a um arquivo, a uma lista deles ou a uma pasta inteira, passando cada ficheiro pelo caminho normal de gravacao: o diff aparece na pilha do log da sessao, entra na pilha de desfazer e a sintaxe e validada. E o caminho para converter/limpar muitas linhas iguais em N ficheiros (comentarios, atributos, nomes) sem escrever um script - um script que grave ficheiros NAO aparece no log da sessao nem entra no desfazer. `caminho_relativo` aceita um caminho por linha; uma pasta e varrida recursivamente pelo `filtro` (padrao "*.xml"). `padrao` e a expressao (suporta grupos e flags inline, ex: "(?m)^\s*<!--"); `substituicao` aceita retro-referencias (\1). Ficheiros sem nenhum casamento ficam intactos. Se a expressao nao casar em nenhum, nada e gravado.
