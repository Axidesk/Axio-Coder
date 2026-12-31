# tool_gerenciar_preferencias

Lê e escreve as preferências PERMANENTES do utilizador: só o que vale em
QUALQUER projeto (gosto e regra global). Regra de um domínio ou projeto (jogo,
Unreal, Tibia, site/landing, publicação, vídeo, preview, ferramenta do Axio)
NÃO vira preferência: vive numa SKILL (criar ou editar a existente).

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
- `categoria`: hoje o gosto visual global vive em `INTERFACE` (sem ela entra em
  OUTROS). Categoria nova só quando o assunto não couber em nenhuma.
- Antes de gravar, perguntar: isto vale num projeto de outro tipo? Se não, é
  SKILL, não preferência.
- CONDUTA, ORGANIZACAO DE PASTAS, TEXTO/IDIOMA e MEMORIA nÃO são preferencia:
  são REGRA e vivem no código (DIRETRIZ_CONDUTA, DIRETRIZ_ARQUIVOS,
  DIRETRIZ_TEXTO e DIRETRIZ_MEMORIA em src/backend/ai/instructions.py). Preferência
  é GOSTO do utilizador (ex.: input arredondado, sem bordas), conferível no ecrã.
- O que é do projeto aberto (padrao da janela do Axio) vai com `escopo='projeto'`.

## Parâmetros

- `acao` (obrigatório): `listar` | `ler` | `escrever` | `acrescentar` | `remover`.
- `area`: a chave da preferência (ex.: `bordas`, `transicoes`).
- `texto`: o conteúdo (em `escrever` e `acrescentar`).
- `titulo`: a frase curta em maiúsculas que o utilizador lê (em `escrever`).
- `categoria`: agrupa no índice (em `escrever`); em `ler`, seleciona a categoria.
