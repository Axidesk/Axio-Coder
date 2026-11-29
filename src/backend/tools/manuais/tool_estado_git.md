# tool_estado_git

Esta e a descricao completa da ferramenta, tal como estava no prompt antes de
ser encurtada. O que ficou no esquema e o efeito e o formato dos valores; a
prova, o mecanismo e as armadilhas ficam aqui.

## O QUE ELA FAZ, POR INTEIRO

Retrato do repositorio git numa so chamada: raiz, branch e relacao com o remoto, ultimo commit, as tags com o commit que apontam e quantos commits ficaram por cima, o que esta em stage e o que mudou fora dele, e - com diff=True - as proprias linhas que mudaram desde o ultimo commit, que e o que permite escrever a mensagem do commit sem ir ler os ficheiros um a um (ficheiros de credencial ficam de fora do diff). Use ANTES de commitar (ver o que entra) e ao escolher o nome de uma tag: o 'git tag --list' local nao diz se o nome ja foi publicado, para isso use 'git ls-remote --tags origin' pelo tool_executar_processo. Le tambem a VITRINE do remoto pela API do GitHub quando o origin e um repositorio publico: descricao, topics, licenca, estrelas, discussions e quantos RELEASES existem - e a diferenca entre a tag (que so leva o codigo) e o Release (que notifica quem segue o repositorio). Nao escreve nada no repositorio: so le.
