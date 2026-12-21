# tool_listar_arvore

Mapeia recursivamente a árvore/estrutura de pastas e arquivos do projeto em formato de
árvore (com ramos e indentação), já ignorando pastas inúteis (node_modules, .git,
__pycache__, binários etc.).

- USE ESTA ferramenta (não `tool_listar_pasta`) quando precisar descobrir a estrutura
  geral do projeto ou localizar onde um arquivo/pasta está, sem navegar pasta a pasta.
- Pastas muito grandes são truncadas com aviso explícito `( +N itens ocultos)`.
- Binários e pastas de build ficam fora da árvore por desenho: para auditar um
  diretório exato (e saber quantos itens foram ocultados) use `tool_listar_pasta`.

## Parâmetros

- `caminho_relativo`: subpasta a mapear (vazio = raiz do projeto).
- `profundidade_max`: limita os níveis.
- `max_entradas`: teto de entradas listadas.
