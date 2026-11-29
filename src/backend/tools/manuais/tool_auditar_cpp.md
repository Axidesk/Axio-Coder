# tool_auditar_cpp

Esta e a descricao completa da ferramenta, tal como estava no prompt antes de
ser encurtada. O que ficou no esquema e o efeito e o formato dos valores; a
prova, o mecanismo e as armadilhas ficam aqui.

## O QUE ELA FAZ, POR INTEIRO

Varre um projeto C/C++ e cruza o que cada ficheiro DECLARA com o que DEFINE: metodos declarados na classe e nunca definidos (erro de linker garantido), definicoes sem declaracao correspondente, o mesmo simbolo definido em dois sitios (violacao ODR), includes com aspas que apontam para ficheiros que nao existem no projeto e cabecalhos sem guarda. Le a arvore (tree-sitter), nao o texto: nao confunde uma chamada com uma definicao nem um nome escrito num comentario com codigo. Sem caminho, varre a pasta do projeto aberto. Use antes de compilar e sempre que mexer em cabecalhos. ANTES DE EDITAR O MOTOR esta varredura sozinha NAO chega: varrer o projeto inteiro desde a raiz pelo simbolo E pelos nomes vizinhos (o mecanismo pode viver noutra classe), procurar branch vazio, TODO, else-if sem corpo e campo que se escreve e nunca se le, e seguir a cadeia quem escreve -> quem le -> quem decide -> quem limpa. O que parece faltar no motor costuma estar escrito e so nao estar ligado: criar antes de PROVAR que nao existe e o defeito a evitar, e uma varredura truncada nao prova ausencia.
