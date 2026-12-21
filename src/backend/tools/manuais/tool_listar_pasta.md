# tool_listar_pasta

Lista o conteúdo de uma pasta. Use sem argumentos para a raiz ou passe `caminho_relativo`
para explorar subpastas.

- Ignora por predefinição pastas de build/sistema (Release, Debug, obj, node_modules,
  .git, nomes com ponto inicial) e binários, mas DIZ quantos ficaram de fora.
- `incluir_ocultos=true` lista-os também, marcados.
- Uma pasta com mais de 200 itens mostra os primeiros 200 e diz quantos ficaram de
  fora — para achar um ficheiro numa pasta enorme use `tool_localizar_arquivos`.

## Parâmetros

- `caminho_relativo`: pasta a listar (vazio = raiz).
- `incluir_ocultos`: inclui build/sistema/ocultos/binários (marcados).
