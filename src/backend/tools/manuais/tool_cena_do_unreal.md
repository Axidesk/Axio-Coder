# tool_cena_do_unreal

Poe o ponteiro 2D com o nome de cada agente por cima do viewport do Unreal, e diz onde cada um cai na tela. **Nao cria nada na cena**: nem atores, nem esferas, nem rotulos.

## Quando usar

Quando o trabalho corre em varios agentes e o utilizador tem o Unreal aberto e a frente. Sem o Unreal aberto, ou sem o MCP do Unreal ligado, NAO chames esta ferramenta - ela falha.

Na pratica raramente precisas de a chamar: a telemetria dos subagentes (`subagentes._avisar` -> `cena.espelhar`) ja poe os ponteiros sozinha. Esta ferramenta serve para registar nomes a mao (ensaiar, mostrar) ou para ler o retrato.

## Acoes

- `marcar` (padrao) - regista os agentes e devolve a posicao de cada um na tela. Nada e criado no nivel.
- `tela` - so a projecao: `x` e `y` normalizados de 0 a 1 (0,5 e o centro), e `na_tela` diz se caiu dentro do enquadramento. Um ponto atras da camera devolve `erro`.
- `retrato` - grava um PNG do viewport (CaptureViewport). So rotula ATORES da cena, nunca os ponteiros 2D: serve para eu ver o Unreal, nao para provar o ponteiro. Olha para o PNG com `tool_ver_imagem` antes de dizer que esta pronto.
- `limpar` - remove os marcadores 3D antigos (tag `axio_agente`) e esvazia os ponteiros.

## Parametros

- `agentes` - JSON com a lista: `[{"nome": "memoria"}]`. So o `nome` conta; coordenadas sao ignoradas (o ponteiro e 2D e nasce em fila a frente da camera, espalhados 280 cm).
- `destino` - caminho do PNG. Vazio grava em `gerados/unreal/imagens/<data>_<hora>_agentes.png`.

## Como o ponteiro anda sozinho

A telemetria dos subagentes escreve o estado em memoria e um fio de fundo empurra para a janela sobreposta no maximo uma vez a cada 1,2 s. A **projecao** (a ida ao MCP) e guardada 4 s: cada projecao custa ~1,5 s por ponto e a fila do MCP e a mesma por onde os agentes falam com o editor - sem cache, os agentes ficavam a espera do desenho.

## Armadilhas medidas

- O despacho do MCP e `call_tool` com `toolset_name` (o conjunto, ex. `EditorToolset.EditorAppToolset`) e `tool_name` (curto, ex. `GetCameraTransform`). Com o nome inteiro da ferramenta responde "Tool ... not found".
- `GetCameraTransform` e `WorldPosToScreenCoords` custam ~1,5 s cada pelo MCP. Sao tres chamadas por publicacao sem cache (1,5 s -> 3 s de trabalho por desenho).
- `CaptureViewport` recusa `captureTransform` nulo com "input param captureTransform needs a default value", mesmo dizendo o esquema que e opcional. Vai `None` e, se recusar, a transformacao real da camera.
- As anotacoes do `CaptureViewport` rotulam TODOS os atores da classe filtrada: sem `classFilter` e `maxLabels`, o retrato sai cheio de rotulos de landscape e HLOD.
- A janela do Unreal tem de estar A FRENTE para o ponteiro aparecer; senao a janela sobreposta ficaria a tapar o proprio Axio.
