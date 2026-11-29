# tool_cena_do_unreal

Espelha os subagentes na cena do Unreal: um marcador com o nome de cada agente, no lugar onde ele trabalha, mais a posicao desse marcador convertida para coordenada de tela.

## Quando usar

Quando o trabalho corre em varios agentes e o utilizador tem o Unreal aberto: em vez de ler nomes numa lista, ele ve os marcadores na cena e o retrato com os nomes por cima do viewport. Sem o Unreal aberto, ou sem o MCP do Unreal ligado, NAO chames esta ferramenta - ela falha.

## Acoes

- `marcar` (padrao) - apaga os marcadores anteriores, cria um por agente e leva a camera a enquadrar todos (FocusOnActors). Devolve a posicao de cada um e ja a projecao na tela.
- `tela` - so a projecao: o `x` e o `y` normalizados de 0 a 1 (0,5 e o centro), e `na_tela` diz se caiu dentro do enquadramento. Um ponto fora do frustum devolve `erro` ("Unable to convert position into screen space") quando fica atras da camera.
- `retrato` - grava um PNG do viewport com os nomes dos atores desenhados por cima pela API da Epic (CaptureViewport com anotacoes). Devolve o caminho, os atores rotulados com o pixel em que ficaram e a distancia a camera. Olha para o PNG com `tool_ver_imagem` antes de dizer que esta pronto.
- `limpar` - remove todos os marcadores (procura pela tag `axio_agente`).

## Parametros

- `agentes` - JSON com a lista: `[{"nome": "memoria", "x": -400, "y": 0, "z": 100}]`. So o `nome` e obrigatorio; sem coordenadas os agentes ficam alinhados em fila, espacados 420 cm e a 100 cm do chao, e o `FocusOnActors` garante que todos caem no enquadramento.
- `destino` - caminho do PNG. Vazio grava em `gerados/unreal/imagens/<data>_<hora>_agentes.png`.

## Como o ponteiro anda sozinho

A telemetria dos subagentes (`subagentes._avisar`) escreve o estado em memoria e um fio de fundo empurra o rotulo para o Unreal no maximo uma vez a cada 1,2 s. Nao se chama o MCP a cada evento: com 4 agentes e 12 passos, isso seriam dezenas de pedidos e o editor engasgava.

## Formas por agente

`add_sphere`, `add_cube`, `add_cone`, `add_cylinder` - uma por agente, pela ordem, para se distinguirem sem material. O nome vai no rotulo do ator (`set_label`), e e esse rotulo que o `retrato` desenha.

## Armadilhas medidas

- O despacho do MCP e `call_tool` com `toolset_name` (o conjunto, ex. `EditorToolset.EditorAppToolset`) e `tool_name` (curto, ex. `GetCameraTransform`). Com o nome inteiro da ferramenta responde "Tool ... not found".
- `ScreenCoordsToWorld` faz um trace: se houver um ator a frente, devolve a cara dele e nao o chao. Para achar o chao, trace mais longe ou use `trace_world`.
- `find_actors` exige `name`, `tag` e `collision_channels` no esquema, mesmo quando so a tag interessa: passa `name: ""` e `collision_channels: []`.
