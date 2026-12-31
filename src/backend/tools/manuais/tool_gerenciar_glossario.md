# tool_gerenciar_glossario

Esta e a descricao completa da ferramenta, tal como estava no prompt antes de
ser encurtada. O que ficou no esquema e o efeito e o formato dos valores; a
prova, o mecanismo e as armadilhas ficam aqui.

## PADRÃO DE ESCRITA (31/12/2026)

- `descricao`: UMA frase curta (até ~100 caracteres) dizendo, para o utilizador leigo, o que a
  coisa E tal como se vê na interface. Sem nomes técnicos, siglas, ficheiros, funções nem CSS
  — é este texto que aparece no tooltip quando ele escreve o termo ou um alias.
- `detalhe`: a informação técnica que interessa ao AGENTE (mecanismo, arquivo/função, armadilhas,
  histórico útil). Não aparece ao utilizador; vai no DETALHE injetado no prompt. Toda a prosa
  técnica vive aqui, nunca na `descricao`.
- Os termos sao agrupados por AREA do codigo (EDITOR, PAINEL, ESTILO, TELA, VISUALIZADOR,
  FERRAMENTAS, SERVICOS, MEMORIA, IA, ROTAS, GEOMETRIA, BACKEND, JANELA, GERADOS, DADOS,
  OUTROS — derivada do `arquivo` quando o termo nao traz `categoria`).
- No editor (Uso de dados → Global) cada area abre com `## AREA` e a numeração
  REINICIA em cada area: `### TERMO 1: nome - dd/mm/aaaa`. A data (`atualizado`) é gravada sozinha.
- No prompt entra só o INDICE por area (os nomes dos termos); o identificador, o arquivo, a
  `descricao` e o `detalhe` entram em DETALHE quando a mensagem menciona o termo, ou por
  `acao='listar', termo=...`.

## O QUE ELA FAZ, POR INTEIRO

Gerencia o glossario de termos leigos -> codigo DE CADA AREA (a principal em data/glossary.json, as outras em data/glossarios/<chave>.json). Use quando descobrir um termo leigo do usuario mapeado para um identificador real (ex: 'icone do editor' -> '#btn-editor'). acao='escrever' grava com filtro critico + dedup no backend; acao='listar' mostra os termos (passe 'termo' - um ou varios, um por linha - para filtrar por termo, alias ou identificador, em vez de despejar o acervo inteiro); acao='verificar' remede a linha real de cada identificador, SEGUE o simbolo quando ele mudou de ficheiro (alvo reapontado sozinho quando so ha um sitio que o define; com varios candidatos, fica a proposta no relatorio) e reporta o que continua ausente; acao='remover' apaga. Use com criterio: so salve termos concretos e verificados no codigo, para nao poluir o glossario (ele e injetado no seu contexto toda rodada).
