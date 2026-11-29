# tool_mover_bloco_verbatim

Esta e a descricao completa da ferramenta, tal como estava no prompt antes de
ser encurtada. O que ficou no esquema e o efeito e o formato dos valores; a
prova, o mecanismo e as armadilhas ficam aqui.

## O QUE ELA FAZ, POR INTEIRO

Move um bloco/range de linhas (ou um bloco delimitado por tags, ex: '<style>...</style>') de um arquivo para outro copiando os bytes exatos do disco (verbatim, sem redigitar). Use OU linha_inicio/linha_fim OU tag_abertura/tag_fechamento (com 'ocorrencia' para escolher qual bloco quando houver mais de um). Remove o bloco da origem e verifica por SHA-256 e por presença/ausência que saiu inteiro da origem e entrou idêntico no destino. Ideal para CSS/HTML/blocos de texto que tool_mover_funcao_verbatim não cobre. Use SEMPRE para mover blocos grandes em vez de fatiar manualmente. Com 'arquivo_destino' VAZIO ele SO APAGA o bloco da origem, sem criar destino nenhum - e o caminho para tirar um trecho grande (corpo de email, bloco de HTML, lista) sem o redigitar no tool_substituir_texto.
