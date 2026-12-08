# tool_agentes

Divide um trabalho em subagentes que correm **ao mesmo tempo e em segundo plano**.

A chamada devolve no instante em que a leva arranca. **Nao ficas parado a espera**: o
resumo de cada agente cai na fila de instrucoes ao vivo e chega-te entre duas chamadas
ao modelo, como qualquer recado do utilizador. Segue o teu trabalho; le quando chegar.

Podes chamar **varias vezes na mesma rodada** - uma leva por cada trabalho novo que
apareca. Cada leva fica separada no painel do contexto por um fio horizontal, com o
resumo dela por baixo.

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

`trabalhadores` (opcional) - **quantos agentes trabalham ao mesmo tempo, e a decisao
e TUA**. Nao existe um 4 automatico: olha o trabalho e escolhe.

| Situacao | Trabalhadores |
|---|---|
| 2 ou 3 tarefas curtas e independentes | 2 |
| leva media (5 a 8 tarefas) | 3 |
| fila longa (9+ tarefas) ou tarefas pesadas em paralelo | 4 |
| uma tarefa grande repartida em duas metades | 2 |

Sem este parametro corre com um por tarefa ate ao teto de 4 - a rede de seguranca,
nao o desenho. Passar mais de 4 e cortado no teto.

A fila continua a ser por demanda: quem acaba pega a proxima, e a leva nao espera
por vagas. O numero de trabalhadores so decide quantos estao ao mesmo tempo.

**Se precisares de mais, chama de novo.** Terminada a leva, os resumos dizem quem
ficou pendente: pedes uma segunda chamada so com o que sobrou, com os trabalhadores
que ela justificar. Nunca metas 16 tarefas numa chamada so por medo de repetir.

## Verificar a leva (o que o maestro faz com o resultado)

Cada agente volta com a **duracao** em segundos. Quando um demora 1,5x a mediana, o
resultado fecha com a linha `demoraram o dobro dos outros: <nomes>`. Isso e o sinal
para OLHAR antes de repetir: no Unreal, o agente que ficou a explorar ferramenta em
vez de criar peca tem o cursor plantado e aparece no rastreio
(`_rastreio_cursores.jsonl`) com **uma** posicao durante dezenas de segundos.

Leitura do numero de posicoes por agente:

| posicoes | significa |
|---|---|
| ~1 por peca | certo |
| 1 so, com 30 s ou mais | empacou a explorar - o briefing dele fugiu da regra |
| 0 | o lote correu inteiro no editor, sem passo para o cursor |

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

- **Teto de 4 agentes ao mesmo tempo**, decidido por `trabalhadores` (ver acima).
  O que passar do teto e cortado e dito no resultado.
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

Chega-te um bloco `[RESULTADO DOS SUBAGENTES]` na fila ao vivo, com um bloco por
agente. Le, **confere contra o disco** (resumo sem prova e palpite com boa letra) e
aplica o que faltar. Se ficou trabalho, lanca uma segunda leva - nao precisas de
esperar pela rodada seguinte.

Nao copies o resumo para a resposta final: o utilizador quer a conclusao, nao o
relatorio de cada agente.

## Provado

Auditoria de tres pastas em paralelo contra a mesma auditoria feita a vez; o resumo
de cada agente volta em separado e a conversa principal nao recebe o conteudo lido.
