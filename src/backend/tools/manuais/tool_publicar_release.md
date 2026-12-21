# tool_publicar_release

Publica no GitHub o Release de uma etiqueta que já existe no repositório. É o Release
que notifica quem segue o repositório e aparece na aba `/releases` — a etiqueta
empurrada sozinha fica invisível para quem não usa a linha de comandos.

- A chave do GitHub vive no cofre, no cartão `github` campo `chave` (classic token com
  o escopo `repo`).
- Sem `notas`, o corpo sai das mensagens dos commits desde a etiqueta anterior.
- Correr duas vezes na mesma etiqueta atualiza o Release em vez de falhar.

## Parâmetros

- `etiqueta` (obrigatório): a tag já existente no repositório.
- `titulo`: título do Release (padrão: a etiqueta).
- `notas`: texto do corpo (markdown).
- `rascunho`: `true` deixa como rascunho.
- `caminho`: pasta do repositório.
- `anexos`: ficheiros a anexar ao Release (um por linha).
