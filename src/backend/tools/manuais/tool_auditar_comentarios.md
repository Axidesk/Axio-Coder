# tool_auditar_comentarios

Esta e a descricao completa da ferramenta, tal como estava no prompt antes de
ser encurtada. O que ficou no esquema e o efeito e o formato dos valores; a
prova, o mecanismo e as armadilhas ficam aqui.

## O QUE ELA FAZ, POR INTEIRO

Lista, substitui ou remove comentarios de codigo por linguagem (Python, JS/TS/Java/C/C++/Go/Rust, CSS, HTML/XML/Vue/Markdown, YAML/TOML/shell/Ruby/INI, SQL). A deteccao e LEXICA: strings, template literals e regex literais nunca sao confundidos com comentarios. acao='listar' mostra cada comentario com linha, tipo (linha/bloco/html/docstring) e um hash curto; 'substituir' troca o corpo de UM comentario (por hash_alvo ou linha_inicio/linha_fim + texto_novo) preservando os delimitadores; 'remover' apaga os comentarios filtrados (tipo, intervalo de linhas, hash_alvo ou filtro_texto) e REVERTE sozinho se a edicao quebrar a sintaxe. Toda a escrita entra na pilha de undo e o retorno traz o SHA-256 antes/depois (passe hash_arquivo_esperado para recusar editar um ficheiro que mudou).
