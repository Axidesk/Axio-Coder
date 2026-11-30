# tool_agentes

Divide um trabalho em subagentes que correm **ao mesmo tempo**.

## Quando usar

Quando o pedido se parte em partes que **nao dependem umas das outras** e cada parte
custa mais em leitura/medicao do que em decisao. Exemplos que valem:

- auditar tres pastas diferentes e resumir cada uma
- investigar o mesmo defeito em tres modulos separados
- levantar o estado de varias areas de um projeto ao mesmo tempo

Quando **nao** usar:

- a tarefa e uma so, sequencial (editar um arquivo, compilar, depurar)
- as partes disputam os mesmos arquivos
- o trabalho precisa de terminal, preview, janelas, git ou MCP - isso e so do agente principal
- o custo nao se justifica: cada agente e uma conversa a mais

## Parametros

`tarefas` (obrigatorio) - JSON com a lista. Cada item:

```json
{
  "nome": "auditor-memoria",
  "tipo": "ler",
  "papel": "auditor de codigo Python",
  "instrucao": "Le src/backend/memory/*.py e lista funcoes mortas, com arquivo:linha.",
  "territorio": ["src/backend/memory"],
  "ferramentas": ["tool_ler_arquivo", "tool_pesquisar_no_projeto"]
}
```

- `nome` - curto, unico, e o que aparece na telemetria e no resumo
- `tipo` - opcional, decide o MODELO do agente (ver abaixo). Sem ele, o programa
  infere pelas ferramentas pedidas: pedir uma ferramenta de escrita torna a tarefa
  pesada, mesmo que o tipo diga o contrario
- `papel` - a especialidade; e o que muda o raciocinio (auditor != implementador)
- `instrucao` - a tarefa DAQUELE agente, completa em si mesma. Ele nao ve a conversa
- `territorio` - pastas/arquivos em que ele pode **escrever**. O que ficar de fora e
  bloqueado pelo programa, nao pelo prompt. Sem territorio, ele nao escreve em nada
- `ferramentas` - opcional; sem isto recebe todas as ferramentas seguras

`objetivo` (opcional) - uma frase com o que o conjunto entrega. Volta no topo do
resultado e ajuda a ler os resumos.

## Que modelo usa cada agente

O modelo do subagente NUNCA sobe acima do maestro (o que esta escolhido no menu do
`+`). Se a tarefa precisa de mais do que ele, ela nao e tarefa de subagente - e tua.

| `tipo` | modelo | raciocinio |
|---|---|---|
| `varrer`, `ler`, `imagem` | o mais leve do provedor do maestro | desligado |
| `escrever`, `computador`, ausente | o maestro, exatamente | ligado |

Medido a 2026-11-29 numa tarefa que exige raciocinio: desligar a cadeia de
raciocinio do DeepSeek poupou 21% dos tokens de saida (418 contra 531) e 15% do
tempo. Em tarefa trivial a diferenca e ruido - o raciocinio ja era curto.

## Regras que o programa impoe

- **Teto de 4 agentes** por chamada. O que passar disso e cortado e dito no resultado.
- **Divisao de territorio aplicada no despacho**: escrever fora da lista devolve
  `[TERRITORIO] ... bloqueado`. Nao insistas na mesma chamada - descreve no resumo.
- **Recursos unicos ficam fora**: terminal, processos, preview, janelas, git,
  memoria, reinicio e a propria `tool_agentes`. Os subagentes nao os recebem.
- **O MCP NAO fica fora**: `tool_mcp` entra no conjunto do subagente (ver
  `paralelo.disponivel_para_subagente`: ele esta em `_SO_EM_FILA`). O que nao se
  parte e a CHAMADA - cada uma passa na fila global do `mcp_cliente`, nunca corre em
  paralelo com outra. E isto que deixa um agente mexer no Unreal ou no Blender.
- **So o resumo volta**. Cada agente tem contexto proprio; o que ele leu fica la.

## O que fazer com o resultado

O resultado e um bloco por agente. Le-os e decide: juntar, corrigir, ou pedir uma
segunda vaga com o que ficou pendente. Nao copies o resumo para a resposta final -
o utilizador quer a conclusao, nao o relatorio de cada agente.

## Provado

Auditoria de tres pastas em paralelo contra a mesma auditoria feita a vez; o resumo
de cada agente volta em separado e a conversa principal nao recebe o conteudo lido.
