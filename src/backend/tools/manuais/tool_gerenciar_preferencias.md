# tool_gerenciar_preferencias

Lê e escreve as preferências PERMANENTES de layout e estilo do utilizador.

O que entra no prompt de cada rodada e o INDICE (categoria -> area · titulo); o texto
de uma area vem por `ler` ou em DETALHE quando a mensagem cita o assunto da area.
O armazem vive no DATA_DIR do Axio e vale em qualquer projeto.

## Ações

- `listar`: indice por categoria (sem o texto). Com `area` devolve o texto dessa area.
- `ler`: o texto completo. `area=...` le uma area (nome exato ou trecho);
  `categoria=...` (ex: `METODO`, `INTERFACE`) le todas as areas daquela categoria.
- `escrever`: grava uma preferencia; a `area` e a chave — escrever na mesma area
  SUBSTITUI o texto, nao acumula. `titulo` (MAIUSCULAS) e `categoria` agrupam no indice.
- `acrescentar`: junta um paragrafo ao texto da area sem o redigitar.
- `remover`: apaga pela `area`.

## PADRÃO DE ESCRITA (31/12/2026)

- `titulo`: frase curta em MAIÚSCULAS que diz a regra (ex.: `SEM BORDAS: SEPARAR POR COR E FUNDO`).
  A data entra sozinha.
- `texto`: EM TÓPICOS — um por linha começando por `- `, cada tópico UMA regra acionável e
  conferível no código. Sem história do bug, sem exemplo decorativo, sem "medido a ...".
  Texto corrido não entra; se passar de ~5 tópicos, condense.
- `categoria`: uma de INTERFACE, TEXTO E IDIOMA, METODO, MEMORIA E PLANOS,
  CONFIGURACOES, PREVIEW E FERRAMENTAS, JOGOS E UNREAL, PUBLICACAO E VIDEO,
  ARQUIVOS E PASTAS, SITES E LANDING (sem ela entra em OUTROS).

## Parâmetros

- `acao` (obrigatório): `listar` | `ler` | `escrever` | `acrescentar` | `remover`.
- `area`: a chave da preferência (ex.: `bordas`, `transicoes`).
- `texto`: o conteúdo (em `escrever` e `acrescentar`).
- `titulo`: a frase curta em maiúsculas que o utilizador lê (em `escrever`).
- `categoria`: agrupa no índice (em `escrever`); em `ler`, seleciona a categoria.
