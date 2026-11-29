# tool_executar_php

Esta e a descricao completa da ferramenta, tal como estava no prompt antes de
ser encurtada. O que ficou no esquema e o efeito e o formato dos valores; a
prova, o mecanismo e as armadilhas ficam aqui.

## O QUE ELA FAZ, POR INTEIRO

Corre um trecho de codigo PHP NUM PROCESSO NOVO e devolve stdout, stderr e o codigo de saida. O trecho vai para um ficheiro temporario do sistema (.php) e e apagado no fim, por isso nada fica na pasta do projeto. E o caminho para PROVAR comportamento em PHP - um site, um script de configuracao, uma funcao lida do disco - em vez de criar ficheiros de sonda. Escreva o codigo SEM a tag '<?php' (ela e posta pelo cabecalho); com ela tambem serve. O cwd e a raiz do projeto aberto, logo um caminho relativo do trecho resolve-se a partir dela. O 'php' costuma NAO estar no PATH quando esta instalado como modulo do servidor web: a ferramenta procura-o nos locais onde os instaladores costumam po-lo (xampp, wamp, laragon, php solto) nas unidades fixas do disco e, se ainda nao o encontrar, aceita o caminho do php.exe em 'interpretador' ou na variavel de ambiente PHP_EXE.
