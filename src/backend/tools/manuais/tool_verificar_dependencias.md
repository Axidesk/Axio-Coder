# tool_verificar_dependencias

Esta e a descricao completa da ferramenta, tal como estava no prompt antes de
ser encurtada. O que ficou no esquema e o efeito e o formato dos valores; a
prova, o mecanismo e as armadilhas ficam aqui.

## O QUE ELA FAZ, POR INTEIRO

Lista as dependencias instaladas que estao atras da ultima versao publicada (PyPI/npm), separando as que podem subir agora das que outro pacote trava, e diz a versao instalada de um pacote especifico. Se o pacote pedido AINDA NAO ESTIVER INSTALADO, consulta os registos oficiais e devolve a ultima versao publicada com as exigencias que ela declara (peerDependencies no npm, requires-python no PyPI) - e o caminho para saber a versao a pedir antes de instalar. Use ANTES de instalar, atualizar ou pinar qualquer dependencia (requirements.txt/package.json): a versao a instalar deve ser a mais recente compativel com o que ja existe, nunca uma versao lembrada de memoria.
