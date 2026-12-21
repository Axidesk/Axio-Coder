# tool_iniciar_plano

Exibe o plano na coluna 3 E grava em `gerados/<projeto>/planos/<ficheiro>.md`,
reescrevendo sempre o mesmo ficheiro (nunca acumula).

## Formato do `plano_json`

```json
[{"id": "etapa_1", "titulo": "Fase 1", "tarefas": ["Fazendo X", "Validando Y"], "corpo": "texto da fase"}]
```

- `objetivo`: o parágrafo do topo do ficheiro (o porquê do plano).
- `ficheiro`: fixa o nome do ficheiro — repetir o mesmo nome continua o MESMO plano,
  com as caixas já marcadas lidas do ficheiro.
- Para ajustar uma fase, chame de novo com o JSON completo já corrigido (nunca
  acrescentar uma segunda versão ao ficheiro).
- `projeto`: escolhe a gaveta de `gerados/` (ex.: `unreal` com o Axio aberto) e fixa-a
  na sessão.

`tool_adicionar_etapa_plano` só serve para uma fase NOVA; para corrigir uma existente é
sempre este tool com o JSON completo.
