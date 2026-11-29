# tool_auditar_ligacoes

Esta e a descricao completa da ferramenta, tal como estava no prompt antes de
ser encurtada. O que ficou no esquema e o efeito e o formato dos valores; a
prova, o mecanismo e as armadilhas ficam aqui.

## O QUE ELA FAZ, POR INTEIRO

Cruza o HTML de um frontend com o que o JavaScript e o CSS procuram e denuncia os orfaos dos dois sentidos: (a) o codigo que aponta para um #id que ja nao existe no HTML - quebra silenciosa, nada rebenta, o elemento so deixa de ser atualizado - e (b) o id/classe que o HTML declara e ninguem usa. Ve tambem o id que um for=/href= aponta e nao existe, a regra de CSS que morreu e a classe que o JS procura e nao existe em sitio nenhum. Le a arvore (tree-sitter) do JS e do CSS: nao confunde um seletor escrito num comentario com codigo, nem um id que o proprio JS cria com um id que ele procura. Reporta ainda o seletor montado por concatenacao, que nao pode ser seguido daqui. Use depois de tirar ou renomear um id no HTML, e antes de apagar estilo. Sem caminho, varre a pasta do projeto aberto.
