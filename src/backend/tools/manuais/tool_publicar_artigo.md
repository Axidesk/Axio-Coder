# tool_publicar_artigo

Esta e a descricao completa da ferramenta, tal como estava no prompt antes de
ser encurtada. O que ficou no esquema e o efeito e o formato dos valores; a
prova, o mecanismo e as armadilhas ficam aqui.

## O QUE ELA FAZ, POR INTEIRO

Publica um artigo ou um post num canal externo de divulgacao, com a chave de API lida do cofre. Sem 'id_artigo' cria (exige 'corpo'; 'titulo' so nos canais que o pedem); com 'id_artigo' atualiza o que ja existe. Cada canal diz o que aceita: o dev.to aceita rascunho - sai como RASCUNHO por omissao ('publicado'=false) para o utilizador rever antes de ir para o ar - e o Bluesky nao tem rascunho, logo exige 'publicado'=true e fica visivel no momento. Os 4 primeiros itens de 'tags' sao os que contam no dev.to; no Bluesky as etiquetas vao no texto do proprio post como hashtags. As imagens tem de ser enderecos absolutos (o repositorio serve as do README pelo raw do GitHub). Antes de sair para a rede, cada imagem - a capa e as que o corpo mostra - e CONFERIDA pelo conteudo: tem de carregar e de ja ter sido OLHADA por mim com tool_ver_imagem; publicar uma imagem que nunca vi, ou que responde 404, fica recusado.
