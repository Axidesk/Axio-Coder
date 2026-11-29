# tool_remover_funcao

Esta e a descricao completa da ferramenta, tal como estava no prompt antes de
ser encurtada. O que ficou no esquema e o efeito e o formato dos valores; a
prova, o mecanismo e as armadilhas ficam aqui.

## O QUE ELA FAZ, POR INTEIRO

Remove uma funcao, classe ou rota inteira de um ficheiro, por nome, sem redigitar nada: o range sai do AST no Python (ja com os decoradores @ incluidos, que de outro modo ficariam orfaos) no JavaScript pelo balanceamento de chaves e no C/C++ e no Rust pela arvore (tree-sitter), ja com os atributos #[...] e a doc /// que ficam por cima do item. A gravacao entra na pilha de undo. RECUSA quando o nome ainda e usado noutro ponto do MESMO ficheiro e lista as linhas - o uso no projeto inteiro confirma-se com tool_pesquisar_no_projeto. Em Python, em C/C++ e em Rust volta a validar a sintaxe depois de cortar e NAO apaga se o corte a quebrar (ex: o corpo ficava so com a funcao removida). Use preview=true para ver as linhas e o SHA-256 sem tocar em nada. E o caminho para apagar codigo morto (regra 17) sem citar o corpo inteiro no tool_substituir_texto.
