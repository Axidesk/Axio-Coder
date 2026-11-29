# tool_validar_sintaxe

Esta e a descricao completa da ferramenta, tal como estava no prompt antes de
ser encurtada. O que ficou no esquema e o efeito e o formato dos valores; a
prova, o mecanismo e as armadilhas ficam aqui.

## O QUE ELA FAZ, POR INTEIRO

Valida a sintaxe de um arquivo (Python, JavaScript, TypeScript, C/C++, Rust, Lua, JSON, CSS, HTML, XML ou PHP) após editar/mover código. Use SEMPRE após edições para confirmar que não quebrou sintaxe — NÃO use comandos proibidos (python, py_compile, node --check, grep, sed, cat, echo) para isso. No HTML confere o balanceamento das tags, os ids repetidos e os tokens mal formados. Num XML com prologo <?xml faz o parse a serio (tag desalinhada, atributo mal fechado); o XML sem prologo continua a ser lido como HTML, para nao acusar ficheiros de terceiros que nunca foram nossos. Em C/C++ a leitura e pela arvore (tree-sitter): palavras que so o pre-processador conhece (Q_OBJECT, signals:, emit) nao contam como erro. Em Rust e em Lua a leitura tambem e pela arvore (tree-sitter), onde os atributos #[...] contam como parte do item. Aceita VARIOS arquivos de uma vez, um por linha no proprio caminho_relativo, e responde num relatorio unico com o total - e o caminho rapido depois de editar em lote. Retorna OK ou o erro com linha/coluna.
