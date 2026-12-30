# tool_gerenciar_preferencias

Lê e escreve as preferências PERMANENTES de layout e estilo do utilizador (bordas,
cores, transições, scrollbar, gestos).

O bloco é injetado em todas as rodadas e vale em qualquer projeto, porque vive no
DATA_DIR do Axio e não na pasta aberta.

## Ações

- `listar`: mostra o que já está registado.
- `escrever`: grava uma preferência. A `area` é a chave — escrever na mesma área
  SUBSTITUI o texto, não acumula.
- `acrescentar`: junta um parágrafo (separado por linha em branco) ao texto da
  área, sem precisar de o redigitar todo. Use quando a `area` já é longa (a
  `configuracoes` tem milhares de chars) e só se quer somar uma regra nova; se o
  parágrafo já estiver no texto, não duplica. Se a área não existir, cria-a.
- `remover`: apaga a preferência pela `area`.

Use `escrever` SEMPRE que o utilizador corrigir um detalhe ou revelar um gosto: é o
mecanismo que faz o estilo dele sobreviver a esta conversa.

## Parâmetros

- `acao` (obrigatório): `listar` | `escrever` | `acrescentar` | `remover`.
- `area`: a chave da preferência (ex.: `bordas`, `transicoes`).
- `texto`: o conteúdo da preferência (em `escrever` e `acrescentar`).
