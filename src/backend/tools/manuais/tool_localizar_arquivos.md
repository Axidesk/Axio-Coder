# tool_localizar_arquivos

Esta e a descricao completa da ferramenta, tal como estava no prompt antes de
ser encurtada. O que ficou no esquema e o efeito e o formato dos valores; a
prova, o mecanismo e as armadilhas ficam aqui.

## O QUE ELA FAZ, POR INTEIRO

Acha um arquivo ou uma pasta pelo NOME, no projeto inteiro, sem navegar pasta a pasta: aceita um nome ('Tibia.url', 'Tibia.exe') ou varios padroes com curinga ('*.spr', 'world.otbm'), um por linha. Devolve o caminho relativo com tamanho e data, agrupado por padrao. Use isto SEMPRE que precisar do caminho exato de algo: adivinhar o caminho a partir da estrutura lida da 'nao existe' em arquivo que esta la, e dois arquivos com o mesmo nome (o cliente do jogo e o cliente do instalador) so se distinguem pela pasta onde vivem e pelo tamanho. Com no_sistema=true procura fora do projeto: por omissao no perfil do utilizador (%USERPROFILE%), ou na raiz indicada em 'pasta' - e o caminho para achar os arquivos que um programa instalado guarda fora do projeto.

## MATERIAL GERADO DO PROJETO (gerados/<projeto>)

O material que o Axio gera ou baixa para um projeto vive em `gerados/<projeto>/...` (no `gerados` do Axio, fora da pasta do projeto). Com OUTRO workspace aberto (ex: a pasta do Tibia74), 'pasta' aceita `gerados/<projeto>/...` e tambem o caminho absoluto dentro desse gerados, sem precisar de no_sistema=true. Ex: `pasta='gerados/tibia74/baixados/monstros/cipsoft'` acha os `.mon`. Dentro da gaveta do projeto aberto, `pasta='baixados'` tambem resolve para `gerados/<projeto>/baixados` quando o projeto nao tem uma pasta com esse nome.
