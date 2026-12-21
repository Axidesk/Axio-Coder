# tool_mover_funcao_verbatim

Move uma função/classe inteira de um arquivo para outro copiando os bytes exatos do
disco (verbatim, sem redigitar, sem simplificar).

- Detecta o range completo da função (início e fim) por AST no Python, por
  balanceamento de chaves no JavaScript e pela árvore (tree-sitter) no C/C++ e no Rust.
- Recusa funções aninhadas, porque o destino recebe o corpo no topo do módulo e a
  indentação herdada o invalidaria.
- Opcionalmente remove a função do arquivo de origem (`remover_origem=true`).
- `preview=true` faz dry-run: mostra linhas + SHA-256 sem escrever/remover nada.
- Retorna o SHA-256 do corpo movido para verificação (confira com
  `tool_verificar_integridade_refatoracao`).

## Parâmetros

- `arquivo_origem` (obrigatório)
- `nome_funcao` (obrigatório)
- `arquivo_destino` (obrigatório)
- `remover_origem`: `true` retira do arquivo de origem.
- `preview`: `true` só mostra o que faria.
