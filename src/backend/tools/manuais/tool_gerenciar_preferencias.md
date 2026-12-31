# tool_gerenciar_preferencias

Lê e escreve as preferências PERMANENTES de layout e estilo do utilizador (bordas,
cores, transições, scrollbar, gestos).

O bloco é injetado em todas as rodadas e vale em qualquer projeto, porque vive no
DATA_DIR do Axio e não na pasta aberta.

## Ações

- `listar`: sem `area` devolve o ÍNDICE (área + tamanho em chars, nunca o texto —
  o texto já está no prompt da rodada). Com `area` devolve o texto dessa área; acima
  de 400 chars sai em prévia curta com o tamanho total (evita despejar 20 mil chars
  no prompt quando só interessa uma área).
- `escrever`: grava uma preferência. A `area` é a chave — escrever na mesma área
  SUBSTITUI o texto, não acumula.
- `acrescentar`: junta um parágrafo (separado por linha em branco) ao texto da
  área, sem precisar de o redigitar todo. Use quando a `area` já é longa (a
  `configuracoes` tem milhares de chars) e só se quer somar uma regra nova; se o
  parágrafo já estiver no texto, não duplica. Se a área não existir, cria-a.
- `remover`: apaga a preferência pela `area`.

Use `escrever` SEMPRE que o utilizador corrigir um detalhe ou revelar um gosto: é o
mecanismo que faz o estilo dele sobreviver a esta conversa.

## PADRÃO DE ESCRITA (31/12/2026)

- `titulo`: frase curta em MAIÚSCULAS que diz a regra (ex.: `SEM BORDAS: SEPARAR POR COR E FUNDO`).
  É o que o utilizador lê no editor (Uso de dados → Global) e o cabeçalho do bloco; a data entra sozinha.
- `texto`: ENXUTO — uma frase acionável e conferível no código. Se passar de ~250 chars,
  corta o que não muda o gesto (sem história do bug, sem exemplo decorativo, sem "medido a ...").
- Escrever de novo na mesma `area` atualiza o texto e a data (`atualizado`).

## Parâmetros

- `acao` (obrigatório): `listar` | `escrever` | `acrescentar` | `remover`.
- `area`: a chave da preferência (ex.: `bordas`, `transicoes`). No `listar`, filtra
  por essa área.
- `texto`: o conteúdo da preferência (em `escrever` e `acrescentar`).
- `titulo`: a frase curta em maiúsculas que o utilizador lê (em `escrever`; sem ele fica
  o nome da área em maiúsculas).
