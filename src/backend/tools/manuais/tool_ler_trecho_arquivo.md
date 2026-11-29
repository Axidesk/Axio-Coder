# tool_ler_trecho_arquivo

Esta e a descricao completa da ferramenta, tal como estava no prompt antes de
ser encurtada. O que ficou no esquema e o efeito e o formato dos valores; a
prova, o mecanismo e as armadilhas ficam aqui.

## O QUE ELA FAZ, POR INTEIRO

Lê linhas específicas de um arquivo. Aceita VARIOS intervalos numa so chamada no campo trechos (ex: "12-60;210-320;1180-1240"): o ficheiro e lido uma vez e cada intervalo sai com o seu cabecalho - use-o em vez de repetir a chamada por bloco. Cada cabecalho diz tambem a definicao mais proxima acima do trecho ("dentro de: ..."), para nao confundir a funcao onde o trecho vive com a que vem antes dele. Passa o parametro revisao (ex: HEAD) para ler a versao do git em vez do disco. Aceita VARIOS ARQUIVOS numa so chamada: um caminho por linha (o caminho pode ter espacos), e cada um pode trazer os seus proprios intervalos depois de " :: " (ex: "src/a.py :: 10-40;90-120"). E o caminho para nao repetir a chamada arquivo a arquivo.
