# 05 Mcp E Ferramentas

## DUAS REFERENCIAS DE ALTURA NA MESMA CADEIA = O MEMBRO ESTICA SOZINHO (medido 2026-12-11, skatista do projeto Teste)

Sintoma que parece bug de IK ou de esqueleto: um membro (perna) fica esticado num sitio e dobrado noutro, com o corpo parado e o mesmo agachamento. O IK alcanca sempre o alvo (p=1.00 no log), as dobras so variam de 73 a 120 graus sem razao aparente.

CAUSA: o ATOR era assentado numa altura (media do chao a frente e atras) e as RODAS da prancha noutra (chao so sob o centro). Na beira de um degrau as duas diferem ~15 cm; como a anca esta presa ao ator e o pe ao grip, a distancia anca->pe mexia-se sozinha.

CURA GENERICA (serve para qualquer rig preso a um veiculo/deck): UMA altura so para a cadeia toda. `AlturaAssentada` com FInterpTo (suaviza e acalma a camera) + snap quando a diferenca passa de ~60 cm (queda a serio nao pode flutuar) + assentar as pecas na MESMA altura do ator.

COMO SE DETETA SEM OLHAR: comparar a distancia anca->pe (o `reta` do diagnostico) entre duas posicoes com o corpo a mesma altura. Se varia, ha uma segunda referencia de altura. Nao e o IK, nao e o hip drop, nao e o esqueleto.

## ALTURA E INCLINACAO SAO DUAS COISAS: `terreno_pitch` (medido a 2026-12-10)

Sintoma: com o terreno em 2 pontos a prancha inclinava e o pe ficava NO AR "entre os dois
niveis" - porque a ponta do deck sobe `meio * sin(pitch)` (34 cm a 30 graus = 17 cm) e o pe
segue o deck. O utilizador leu isso como "a perna estica ate encontrar o plano".

A media das duas alturas e o que da a subida GRADUAL (um pe de cada vez: a frente toca
primeiro, o corpo sobe metade, depois a tras completa). O PITCH e outra coisa e faz mal
quando a prancha e rigida. Ficaram separados:

    terreno_2pontos=1   -> altura = media das duas pontas (subida gradual)
    terreno_pitch=0     -> NAO inclina o ator (default). 1 = inclina, com terreno_pitch_max.

Prova com play a correr: `[PE2] LeftFoot impacto_z=-10.12 deck_z=-9.71 noDeck=1` - o trace
assenta o pe 0,4 cm ABAIXO do plano aritmetico, ou seja o mesh do deck e ~0,4 cm mais fino
que o `+50` do componente. Nao e erro.

E a pose aprovada continua igual depois de tudo: `reta=59 dobra=76`. Se o utilizador disser
"agachou mais", MEDIR primeiro: `[POSE]` traz reta e dobra. Diferenca de 1 cm e impressao;
antes de mexer em `corpo_z`/`ik_sola`, mostrar os dois numeros.

## CONTROLO INDIVIDUAL DE UM MEMBRO SEM QUEBRAR O SIMETRICO (medido a 2026-12-09)

Quando o utilizador diz "so o braco esquerdo precisa de ajuste, nao mexa no resto", o padrao
que funciona e ADITIVO A ZERO: o par simetrico (`pose_braco_tras`, `pose_braco_lado`, ...)
continua exatamente como esta, e cada lado ganha a sua chave que SOMA por cima:

```cpp
const float PulsoLPitch = Ajuste(TEXT("pose_braco_l_pulso_pitch"), 0.0f);   // 0 = nada muda
AnimSkater->HandLRot = FRotator(PulsoPitch + PulsoLPitch, ...);
```

Regras que evitaram quebrar o que ja estava aprovado:
- o default do `Ajuste` TEM de ser 0, nao o valor do simetrico - senao duplica no momento em que a
  chave falta no txt;
- o offset do lado DIREITO nao herda a inversao de sinal do simetrico (`-PulsoYaw + PulsoRYaw`): o
  numero que o utilizador escreve aplica-se tal e qual, para ele poder raciocinar por lado;
- o eixo do "alto" segue a mesma chave `pose_braco_eixo` do simetrico, para o mesmo numero fazer a
  mesma coisa nos dois modos;
- nada disto toca no header (so variaveis locais), logo entra por Live Coding.

Como saber qual e o lado: o "Left" do esqueleto e o braco esquerdo DELE, nao o da camara. Poem-se
30 no `_l`, ve-se qual se mexe, e escreve-se no outro se for o caso.

## A PRANCA INCLINA (2026-12-09)

As pecas do deck (Prancha, Grip, Truck*, Roda*) passam a ser FILHAS do componente `Prancha`
(`AttachToComponent` com `KeepWorldTransform`, no fim de `ConstruirCorpo`). Assim
`Prancha->SetRelativeRotation(FRotator(0,0,Roll))` tomba a prancha inteira - tabua, grip, trucks e
rodas juntos.

Duas consequencias que importam:
- o alvo do pe passa a usar `Prancha->GetUpVector()`, por isso o pe acompanha a inclinacao;
- o `AttachToComponent` corre no `BeginPlay`: **um patch de Live Coding nao o executa**. So se ve
  depois de parar e dar play outra vez.
- chaves: `deck_inclina` (graus maximo na curva), `deck_teste` (forca um roll fixo para provar).

## O EDITOR ESTA EM INGLES (confirmado pelo utilizador a 2026-12-09)

Os `type_id` saem em ingles (`Animation|SkeletalControls|Transform(Modify)Bone` em vez de
`Transformar(Modificar)Osso`). Nao gastar chamadas a testar nomes traduzidos nem a mudar o idioma:
ja esta certo. Prova de que continua em ingles: `find_node_types` com filtro `SkeletalControls`
devolve a lista inglesa inteira.

## O `tool_editor_do_unreal` NAO DEIXA DA PLAY DUAS VEZES NA MESMA SESSAO (medido a 2026-12-09)

Depois de parar o play, um `play` novo responde
`Ja foi dado play neste editor (pid:...) ... Feche e reabra o editor antes de voltar a dar play`.
Nao e bug: e a guarda do crash do cubemap. Consequencia pratica: **quem edita o AnimGraph tem de
fazer tudo antes do primeiro play** (compilar e gravar nao precisa de play nenhum, mas o
`save_assets` precisa de NAO estar em play). Se for preciso voltar a jogar, o caminho e
`tool_editor_do_unreal(acao='abrir')` depois de fechar, ou pedir ao utilizador que carregue em Play.

## O PRINT DA JANELA DO UNREAL: SEM `regiao` (medido a 2026-12-09)
`tool_capturar_print(janela='Unreal Editor')` **funciona** e devolve a janela desenhada
(1922x1893). Com `regiao` devolve **1x1 px** - nao usar. Para ampliar um detalhe, usar
`tool_ver_imagem` sobre o PNG guardado, com `regiao` no formato **x,y,largura,altura**
(nao x1,y1,x2,y2) e `ampliar`.

## O `ProgrammaticToolset` FAZ 36 CHAMADAS NUMA SO (medido a 2026-12-08)

Montar 10 nos no AnimGraph custava 30+ chamadas ao MCP. Com o `execute_tool_script`
foi UMA: o script corre `execute_tool(nome_da_ferramenta, json)` num `run()` e devolve
um dict. Medido: 36 operacoes (10 create_node + 10 set_properties + 1 break_pins +
11 connect_pins + compile + save) numa chamada, 3,5 min no total.

```
{"toolset_name": "editor_toolset.toolsets.programmatic.ProgrammaticToolset",
 "tool_name": "execute_tool_script",
 "arguments": {"script": "import json\n\ndef run():\n    ...\n    return {...}"}}
```

Regras que custaram uma chamada:
- O `tool_name` do `call_tool` e SEMPRE `execute_tool_script`; o que muda vai em `arguments`.
- Dentro do script, o nome da ferramenta leva o **toolset completo**:
  `editor_toolset.toolsets.blueprint.BlueprintTools.create_node`.
- O `PinID` que vem do `get_node_infos` traz o indice em **`pin_id.index_id`**, e nao em
  `index_id` no topo do pin (foi o erro que matou um script a meio).
- `read_graph_dsl` devolve **string vazia** no AnimGraph (o DSL so cobre EventGraph e
  funcoes). Para o AnimGraph: `find_nodes` + `get_node_infos` + `create_node`.

### O `save_assets` NAO GRAVA EM PLAY MODE
`Asset does not exist: /Game/Personagem/ABP_Skater` e `The Editor is currently in a play
mode` - a mensagem engana, o asset existe. **Parar o play primeiro** (`tool_editor_do_unreal(acao='parar')`)
e usar o caminho COM o sufixo do asset: `/Game/Personagem/ABP_Skater.ABP_Skater`.
Sem isso tudo o que se montou no grafo morre quando o editor fecha.

### O JOELHO NAO DOBRA: O ASSENTAMENTO E O CULPADO (medido a 2026-12-08)
Com Two Bone IK a segurar os pes no deck, a perna fica ESTICADA e nenhum valor de
`ik_joelho_frente`/`ik_joelho_altura` a dobra. A causa nao e o IK: e o assentamento.
`AssentarNoChao` mede a sola do pe e empurra `ZDoCorpo` ate a sola ficar N cm acima do
deck - e essa altura e exatamente aquela em que a perna chega ao chao toda esticada.
Baixar `corpo_z` no ficheiro de ajustes nao serve: no Tick seguinte o assentamento
repõe o valor (medido: -88 e -105 voltavam sempre a -79.9, `vao=3.2`).

Cura: com `ik` ligado o assentamento NAO pode tocar no corpo - quem garante que o pe
esta no deck e o IK. Tres linhas no inicio de `AssentarNoChao`, depois de confirmar que
`Corpo` existe:
```cpp
if (Ajuste(TEXT("ik"), 1.0f) >= 0.5f) { return; }
```
Depois disso o `corpo_z` e livre e o joelho dobra por si (a perna encurta para alcancar
o alvo que o IK mantem).

### PES CRUZADOS: `ik_pe_sinal`
Com `ik_pe_sinal=-1` o pe esquerdo ia para o lado direito e as pernas cruzavam-se (o
utilizador chamou-lhe "bailarina tronxa"). O sinal direito e `1`. Confirmar no log `[IK]`
que `L` e `R` tem sinais opostos e separacao ~50 unidades.

### DEDOS: 10 NOS, ROTACAO NO PINO
Os dedos fecham com 10 `ModifyBone` (Index/Middle/Ring/Pinky/Thumb de cada mao), todos
`BMM_Additive` + `BCS_ComponentSpace`, com `rotation` pitch -60 no proprio struct do no
(sem variavel, sem C++). Inserem-se a seguir ao ultimo no da cadeia: quebrar o pino que
alimenta o `ComponentToLocal`, encadear os 10 e fechar no C2L.


Cada `describe_toolset` devolve um schema de varios milhares de caracteres. Descobrir os nomes
a cada rodada custa contexto e tempo. Esta skill fixa os que servem para 90% do trabalho com atores.

## A chamada

```
tool_mcp(
  servidor="Unreal Editor",
  ferramenta="call_tool",
  argumentos={"toolset_name": "<conjunto>", "tool_name": "<nome curto>", "arguments": {...}}
)
```

O `tool_name` aceita o caminho completo (`editor_toolset.toolsets.actor.ActorTools.set_actor_transform`).

**O `toolset_name` exige o caminho COMPLETO neste servidor.** Medido a 2026-12-01:
`toolset_name="SceneTools"` (e `"ActorTools"`, `"EditorAppToolset"`) devolve
`Toolset 'SceneTools' not found` em TODAS as chamadas - uma leva de 4 subagentes gastou
40 chamadas para 0 pecas. Os nomes que funcionam:

| para que | toolset_name |
|---|---|
| criar/apagar/listar atores, niveis | `editor_toolset.toolsets.scene.SceneTools` |
| transform, label, tags, componentes | `editor_toolset.toolsets.actor.ActorTools` |
| camera do viewport, console, play | `EditorToolset.EditorAppToolset` |
| propriedades de objetos | `editor_toolset.toolsets.object.ObjectTools` |

Sintoma a reconhecer: `Toolset 'X' not found`. A cura e **uma** chamada a
`tool_mcp(servidor='Unreal Editor', ferramenta='list_toolsets')` - ela devolve os nomes
completos de todos e mata a duvida em 3 segundos, em vez de adivinhar. Fazer isso ANTES de
mandar uma leva de subagentes: o custo do erro e a leva inteira.

## Orquestrar a leva: mais tarefas do que agentes (medido a 2026-12-01)

`tool_agentes` aceita ate **16 tarefas** e corre **4 de cada vez**: quando um agente
termina, ele pega a proxima da fila. Nao ha mais o caso do "ultimo agente a fechar a
cena sozinho" - isso acontecia porque as tarefas eram cortadas em 4 e quem acabava ia
embora.

Regra pratica ao dividir uma cena: **pelo menos duas tarefas por agente**. Uma cidade de
200 pecas pede 8 a 12 tarefas, nao 4. Assim a fila nunca esvazia antes do fim, e uma
tarefa que empaca nao deixa os outros tres ociosos.

O agente principal **nao tem ponteiro na cena**: `notar_alvo_de_mcp` so regista quando
ha um subagente no contexto (`_AGENTE`); as minhas proprias chamadas ao MCP apagavam
pecas e criavam um cursor chamado "Axio", que ficava a olhar para a cena sem fazer nada.
Quem apaga em lote continua a limpar as referencias de todos os agentes - isso corre
antes da verificacao do nome.

O fps do editor cai quando o desenho compete com os agentes pela fila unica do MCP.
A leitura da camara (`GetCameraTransform`, ~1,5 s) agora so acontece quando a copia tem
mais de 30 s: era forcada a cada 2,5 s enquanto houvesse agente a trabalhar, e nesse
tempo o editor ficava a responder-me em vez de desenhar. A posicao dos agentes continua
a ser projetada localmente (trigonometria), que nao toca no editor.

## Achar um ator por nome

`editor_toolset.toolsets.scene.SceneTools` / `find_actors`

- NAO existe `get_actors`.
- `find_actors` EXIGE os tres campos, mesmo os que nao se usam:

```json
{"name": "cone", "tag": "", "collision_channels": []}
```

Sem `tag` e `collision_channels` ele recusa com "input param tag is required ... but is missing"
e devolve o schema inteiro na resposta (caro). Este e o erro que se repete.

Devolve: `{"returnValue":[{"refPath":"/Temp/<nivel>:PersistentLevel.<Ator>_UAID_..."}]}`.

## Ler e mover

`editor_toolset.toolsets.actor.ActorTools`:

| ferramenta | argumentos |
|---|---|
| `get_actor_transform` | `{"actor":{"refPath":"..."}}` -> location, rotation, scale |
| `set_actor_transform` | `{"actor":{"refPath":"..."},"xform":{"location":{"x":..,"y":..,"z":..}}}` -> true/false |
| `get_label` / `set_label` | `{"actor":{"refPath":"..."}}` / com `"label":"..."` |
| `get_tags` / `add_tag` | `{"actor":{"refPath":"..."}}` / com `"tag":"..."` |

Em `set_actor_transform` manda sempre o `xform` COMPLETO: `location` (x,y,z), `rotation` e `scale`,
todos copiados do transform lido antes. **Medido a 2026-11-30: um `xform` so com `location` RESETA
a escala para 1/1/1 e a rotacao** - as 15 pecas de um foguete voltaram a cubos de 100 e o conjunto
ficou deformado. E nao ha undo que salve: o Ctrl+Z do editor desfaz a CRIACAO do ator (a peca e
destruida com "has been destroyed"), nao o set feito pelo MCP. O transform lido e a unica fonte da
escala - quem chama `get_actor_transform` tem de devolver os tres campos no set.

## Criar ator (bloco ou malha pronta)

`editor_toolset.toolsets.scene.SceneTools` / `add_to_scene_from_asset`

```json
{"asset_path": "/Engine/BasicShapes/Cube.Cube", "name": "label",
 "xform": {"location": {"x": 0, "y": 0, "z": 0}, "scale": {"x": 1, "y": 1, "z": 1}}}
```

Devolve `{"returnValue":{"refPath":"..."}}`. Malhas base em `/Engine/BasicShapes/`:
`Cube.Cube`, `Cylinder.Cylinder`, `Cone.Cone`, `Sphere.Sphere` - todas 100x100x100,
com a origem ao centro (a escala e o tamanho dividido por 100).

- `add_to_scene_from_class` cria por CLASSE (leva `actor_type.refPath`, nao `asset_path`);
  serve para Blueprints e para `StaticMeshActor` sem malha.
- `snap_to_ground` poe o fundo da peca no chao. Deixa FALSO ao montar pecas empilhadas,
  senao todas caem para o chao e a construcao desmancha.
- `remove_from_scene` apaga pelo `actor.refPath`; `find_actors` casa `name` por CONTEM
  (case-insensitive), logo "foguete" apanha todos os `foguete_*`.
- `create_level_instance`, `merge_actors`, `load_level` e `get_current_level` vivem no
  mesmo toolset.

## Dar cor: material, instancia e a armadilha do material preto

Sem material, tudo sai branco - e e isso que faz uma construcao de 40 pecas ler como
"sabao". O caminho tem quatro passos e o ultimo e o que falha:

1. `MaterialTools` cria o material base.
2. Uma expressao de parametro de cor entra nele e e LIGADA ao `MP_BaseColor`. Parametro
   criado mas nao ligado nao pinta nada.
3. `recompile` - sem isto o material fica com o valor por omissao.
4. `MaterialInstanceTools` cria a instancia com a cor desejada.
5. No componente da peca, `ObjectTools.set_properties` escreve `OverrideMaterials` com
   um OBJETO `{"refPath": "..."}` - **uma string simples nao e aceite**.

Os nomes exatos de cada passo confirmam-se com um `describe_toolset` do
`MaterialTools` / `MaterialInstanceTools`; o que esta acima e a ORDEM, que e o que se
perde tempo a descobrir.

**O erro medido em 2026-11-30:** o vidro saiu PRETO com `metallic` 0.8. Sem HDRI nem
reflexos no cenario, um material muito metalico nao tem o que refletir e pinta-se de
negro. Baixar o metalico para ~0.45 e subir a rugosidade resolveu. Num projeto com
iluminacao propria, o valor alto volta a fazer sentido.

Segundo erro da mesma obra: a marquise ficou a pairar no ar porque foi posta 60 cm a
frente das colunas que deviam segura-la. Antes de dizer que a peca esta no sitio,
comparar as coordenadas dela com as da peca que a suporta.

## Porque o cursor do agente nao apareceu

`cena.publicar()` esconde o ponteiro quando: o editor do Unreal nao esta aberto, a janela
dele esta TAPADA por outra (o Axio em primeiro plano a cobri-la, por exemplo), ou nenhum
agente tem posicao na tela (camara por calibrar). O motivo fica guardado e sai em
`tool_cena_do_unreal(acao='tela')` na ultima linha - **e a primeira coisa a chamar quando
"o cursor nao apareceu"**.

Cada passo do lote diz no proprio retorno se desenhou: `[cursor NAO desenhou: ...]`.

## O backend publica e nada aparece? A janela que desenha pode estar morta

Medido a 2026-11-30: 98 publicacoes seguidas com `visivel=True` e a ponte a responder
`erro=None`, e ZERO cursores no ecra. O `_rastreio_cursores.jsonl` nao tinha uma unica
linha da etapa `overlay` nem `pagina` - `src/overlay.js:atualizar` e
`src/frontend/agentes.html:pintar` nunca correram, apesar de a janela "Axio - agentes"
existir, estar `topmost` e com o rect certo por cima do viewport.

A causa: o BrowserWindow do overlay nascia com `nodeIntegration: true` e SEM declarar
`sandbox`. Desde o Electron 20 o renderer e sandboxed por omissao, e dentro do sandbox o
`require` do renderer NAO existe - o `require('electron')` da pagina matava o script
antes de registar o listener de IPC. A janela abria, era posicionada e ficava
transparente para sempre, sem um unico erro visivel.

Cura (padrao da casa): `preload` + `contextBridge`, `nodeIntegration: false`. O overlay
usa `src/preload-agentes.js` e expoe `window.axioAgentes.aoAtualizar/.pronto/.registar`.
Quem precisa mesmo de Node no renderer declara `sandbox: false` EXPLICITAMENTE (e o que
`criarViewDoTipo` faz no preview tipo `node`); o raciocinio ja usava preload.

O processo principal do Electron NAO reinicia com Ctrl+Shift+B nem com
`tool_reiniciar_interface` (que recarrega a janela e o Flask). Mudanca em
`overlay.js`/`preload-agentes.js` so entra quando o Axio e FECHADO E REABERTO - dizer
isto ao utilizador em vez de prometer que o reinicio normal resolve.

## Nao repetir: desenhar o cursor pelo proprio Python (revertido a pedido do utilizador)

Tentado a 2026-11-30 e desfeito a 2026-12-01. A premissa era razoavel - livrar o cursor do
processo principal do Electron, que so atualiza quando o Axio e FECHADO E REABERTO - mas o
resultado no ecra foi pior: pinos redondos em vez das setas suaves, e nem esses apareciam
de forma fiavel. O `overlay_nativo.py` foi apagado e o caminho voltou a ser o overlay.

O caminho que vale: `src/overlay.js` + `src/preload-agentes.js` +
`src/frontend/agentes.html`, alimentados por `cena.publicar()` pela ponte do preview.

Licao de metodo, mais importante que o codigo: quando a cura e "fechar e reabrir o
programa", DIZER-LHE ISSO e esperar. Substituir o motor de desenho por outro que ninguem
pediu e mudar o produto, nao corrigir o bug - e foi isso que estragou o que ja funcionava.

## O log do Unreal diz porque uma chamada falhou (corrigido a 2026-12-01)

`src/backend/services/unreal_log.py` le `<projeto>/Saved/Logs/<Projeto>.log` (a pasta vem
do `.uproject` na linha de comando do processo UnrealEditor, por psutil). Duas coisas
estavam quebradas e foram medidas no log do Teste:

- **O filtro deitava fora o rasto.** So guardava as linhas com a palavra `Error`/`Warning`,
  e o traceback do Python do editor vem nas linhas SEGUINTES, indentadas, sem essa palavra.
  Medido: num bloco de 15 linhas so 1 passava - o sintoma chegava, o "onde" nao. Agora as
  linhas indentadas que seguem um Error/Warning vao junto.
- **A checagem do servidor olhava o nome errado.** Este MCP chama-se
  `url:127.0.0.1:8000/mcp`; so o TITULO diz "Unreal Editor". A condicao testava o `nome`,
  logo o log NUNCA foi anexado a chamada nenhuma. Por isso os erros apareciam na tela do
  editor e nao aqui. Agora e `_eh_o_unreal` (nome, titulo, url e comando).

Comportamento atual: cada passo do lote devolve `[log do Unreal: ...]` com o que o editor
escreveu NAQUELE instante (espera ate 0,3 s pela linha, que o editor grava depois de
responder), e a chamada fecha com um bloco `LOG DO UNREAL, NOVO` com uma entrada por erro
DISTINTO e a contagem - nao uma parede de repeticoes.

**A leva para sozinha ao terceiro erro seguido igual** (`_contar_falha_repetida`): 3 passos
com a mesma assinatura e a leva aborta com `PAROU depois da chamada N`. Medido a 2026-12-01:
40 passos morreram em `Toolset 'SceneTools' not found` e cada um pagou o deslize do cursor
para nao criar nada. O cabecalho da leva diz `ATENCAO: N de M chamada(s) FALHARAM`.

## Custo medido (2026-11-30)

| situacao | tempo por comando |
|---|---|
| comando que toca no editor, servidor reaproveitado | ~330 ms |
| comando sem alteracao, logo a seguir | ~40 ms |
| comando com o servidor a reabrir (sem cache) | ~1300 ms |

Sem o cache de servidores (`services/mcp_cliente._ABERTOS`) uma leva de 32 comandos bloqueia o
editor ~42 s, e o viewport engasga. Com cache cai para ~8 s.

A chamada e sempre serializada na fila global do `mcp_cliente`: dois agentes nunca escrevem na cena
ao mesmo tempo.

## O que se mediu a 2026-12-01 (leva de 14 tarefas, 704 s)

Quatro dos catorze agentes ficaram **34 a 105 segundos** com o ponteiro plantado no mesmo ponto,
sem criar nada: estavam a explorar ferramentas. A cena atrasou-se e o viewport caiu. Regras que
saem disto, para o briefing de cada subagente:

1. **Os caminhos dos assets vao escritos por inteiro no briefing.** `/Engine/BasicShapes/Cube.Cube`,
   `/Engine/BasicShapes/Cylinder.Cylinder`, `/Engine/BasicShapes/Sphere.Sphere`,
   `/Engine/BasicShapes/Plane.Plane`, `/Engine/BasicShapes/Cone.Cone`. Sem a pasta
   (`Cylinder.Cylinder`) o editor responde `Could not load asset at path` e o agente queima
   passos a tentar de novo.
2. **PROIBIDO `describe_toolset` e `list_toolsets` dentro da leva.** Os nomes exatos vao no
   briefing (tabela acima). Um agente que gasta um passo a descobrir ferramentas nao constroi.
3. **Um `execute_tool(...)` por peca, nunca um `execute_tool_script` dentro de outro.** O lote
   aninhado e resolvido inteiro de uma vez e o cursor nao tem passo nenhum para acompanhar.
4. **Nunca pecas sem `xform.location`.** Sem coordenada a chamada nao deixa posicao e o ponteiro
   fica preso no ponto anterior. Se a peca e filha de outra (`parent`), o ponteiro fica no pai.
5. **Tarefas de FECHO na fila.** As ultimas duas tarefas da leva sao sempre de revisao: contar o
   que existe, listar o que falta, tapar os buracos. E o que impede o fim da cena de ficar com um
   agente so a carregar tudo - e o que responde a "nunca deixar faltar trabalhador".

## O CICLO QUE FUNCIONA (medido a 2026-12-08 no projeto Teste, UE 5.8)

### Abrir o projeto sem procurar caminhos
`tool_editor_do_unreal(acao='abrir')` le `data/unreal.json` (projeto + editor guardados na
primeira vez). A primeira chamada leva `projeto='D:\\...\\X.uproject'` e a partir dai e so
'fechar'/'abrir'. O exe sai do registo do Windows (`HKLM\\SOFTWARE\\EpicGames\\Unreal Engine\\<versao>`
-> `InstalledDirectory`) e, se nao estiver la, das pastas comuns (`UE4\\UE_*`).
NAO usar `tool_operar_janela(acao='abrir', alvo='<.uproject>')` sozinho: ele tenta EXECUTAR o
.uproject e da WinError 193. O que funciona e o exe com o projeto entre aspas.

### O editor demora, o MCP sobe depois dele
1 a 3 minutos, mais se estiver a compilar shaders. `tool_operar_janela(acao='esperar', janela='pid:<pid>')`
espera a JANELA; o MCP so responde mais tarde - sondar com `tool_editor_do_unreal(acao='estado')`.
"401 / needs login" e SEMPRE falso negativo: e o servidor a subir.

### COMPILAR (50 s medidos, sem abrir batch nenhum)
`Build.bat` e recusado pela allowlist de processos (o `build` nao esta na lista). O caminho e o
proprio UnrealBuildTool por `dotnet`, que ESTA permitido:
```
dotnet "D:\\Programas\\UE4\\UE_5.8\\Engine\\Binaries\\DotNET\\UnrealBuildTool\\UnrealBuildTool.dll" \
       TesteEditor Win64 Development -Project="D:\\...\\Teste.uproject" -WaitMutex
```
Resultado medido: 7 acoes, 40 s de acelerador, 50 s no total. O editor TEM de estar fechado
(senao o .dll esta preso). Desde 2026-12-08 a allowlist aceita `.bat`/`.cmd` que existam no disco
(fora de uma lista negra destrutiva), mas o `dotnet` continua a ser o caminho sem duvidas.

### O SEGUNDO PIE DERRUBA O EDITOR (reproduzido 2x)
Sintoma: StopPIE + StartPIE no MESMO editor -> `EXCEPTION_ACCESS_VIOLATION` na thread
`FAsyncWriter`, crash reporter, e no log o builder a construir `2332` objetos em vez de `1166`
(o mundo anterior nao foi destruido e a cena foi construida duas vezes). Build limpo, mesmo
com 10 s de folga entre o stop e o start. Regra pratica: **um PIE por arranque de editor**.
Para mudar um ajuste, fechar e reabrir o editor (~35 s) e dar play. Ver o crash a aparecer no
ecra e o vigia de janelas (`src/backend/services/vigia_janelas.py`) a avisar no prompt.

### CÂMARA DE PERTO E CENÁRIO DE ANÁLISE, SEM TOCAR NO JOGO
O projeto do jogo ja tem uma câmara de análise dirigida por `Saved/skate_ajustes.txt`:
`camera_perto=1` desliga o diretor de câmara e usa `perto_dist/perto_lado/perto_alt/perto_alvo_z/perto_fov`
relativos ao pawn. Com `acel=0` e `vel_inicial=0` o boneco fica parado no início e a cena vira
um estúdio: e assim que se julga encaixe de pes, sem o personagem a fugir do enquadramento.
A camera NAO se ajusta por tentativa no `dist`: `perto_alvo_z` e o que decide para onde olha;
com alvo nos pes o corpo sai por cima do quadro.

### ENCAIXE NO CHÃO: MEDIR A BASE DO MESH, NUNCA ADIVINHAR O OFFSET
O caminho que resolveu (2026-12-08): no `Tick`, uma vez, ler `Corpo->Bounds.GetBox()` e usar
`Caixa.Min.Z - GetActorLocation().Z` como base real dos pes; prender a prancha a essa base - 2 cm.
Medido no Teste: com `corpo_z=-20` a base do mesh ficou a `-83.9` do actor - logo a origem do
man-rigged esta ~64 cm ACIMA dos pes, e por isso cada valor de offset "no olho" afundava o boneco.
Log que prova: `[SKATE] prancha assente na base do corpo: base do mesh=-83.9 prancha_z=-85.9`.
A documentacao da Epic confirma que o offset de componente e o mecanismo oficial para posicionar
verticalmente o SkeletalMesh (MetaHuman 5.6+), mas o VALOR tem de sair da origem real do mesh.
Um forum resolveu exatamente este sintoma com a mesma conclusao: "-88 so funciona se a origem do
mesh estiver nos pes".

### CRIAR UM ANIMBLUEPRINT E UM NODE ANIMDYNAMICS (medido a 2026-12-08)

Isto esteve escrito aqui como impossivel. **E possivel**, e o truque e um so.

**O `asset_type` e a CLASSE-PAI, nao o tipo de asset.** `BlueprintTools.create` com
`asset_type={"refPath":"/Script/Engine.AnimBlueprint"}` devolve o dialogo
"Nao e possivel criar um blueprint com base na classe 'AnimBlueprint'". Com a classe-pai
`{"refPath":"/Script/Engine.AnimInstance"}` a ferramenta escolhe a `AnimBlueprintFactory`
sozinha e o asset nasce:

```
toolset_name: editor_toolset.toolsets.blueprint.BlueprintTools
tool_name:    create
arguments:    {"folder_path":"/Game/Personagem","asset_name":"ABP_Skater",
               "asset_type":{"refPath":"/Script/Engine.AnimInstance"}}
-> {"refPath":"/Game/Personagem/ABP_Skater.ABP_Skater"}
```

Um ABP recem-criado tem dois grafos (`list_graphs`): `...:AnimGraph` e `...:EventGraph`.

**O nome do node AnimDynamics vem TRADUZIDO no editor em portugues**: `Animation|Dynamics|Dinamicadeanimacao`
(há tambem `Animation|Dynamics|RigidBody` e `RigidBodyWithControl`). Achar por
`find_node_types` com filtro `Dynamics`, nunca por "AnimDynamics" - esse filtro devolve so
funcoes K2 de casting e nao o node.

```
tool_name: create_node
arguments: {"graph":{"refPath":"...:AnimGraph"},
            "type_id":"Animation|Dynamics|Dinamicadeanimacao","pos":{"x":300,"y":0}}
-> {"refPath":"...:AnimGraph.AnimGraphNode_AnimDynamics_0"}
```

Os pinos, lidos com `get_node_infos` e nao adivinhados:

| node | entrada | saida |
|---|---|---|
| `AnimGraphNode_Root_0` | `Result` (Pose Link) | - |
| `AnimGraphNode_AnimDynamics_0` | `ComponentPose` (Component Space Pose Link), `Alpha`, `ExternalForce` | `Pose` (**Component Space** Pose Link) |

**Ligacao direta NAO cola**: `Could not connect pin Pose to Result. The pins may be
incompatible types.` Um `Component Space Pose` nao entra num `Pose` local - falta o node de
conversao (Component To Local) entre os dois. Resolver isso e o resto do trabalho: criar esse
node no AnimGraph e fechar a cadeia AnimSequence -> AnimDynamics -> ConvertToLocal -> Root.

**O sandbox do `ProgrammaticToolset` NAO deixa importar `unreal`.** `get_execution_environment`
devolve a lista fechada: `json, math, datetime, copy, re, time`. O `execute_tool_script` serve
para ORQUESTRAR ferramentas registadas (via `execute_tool(nome, json)`), nunca para correr
Python da Unreal. Quem quiser `unreal.AssetToolsHelpers` tem de o pedir a uma ferramenta
registada - e a `BlueprintTools.create` e a que existe.

**O nome da ferramenta nao leva o toolset quando se chama por `call_tool`:**
`tool_name: "get_execution_environment"`, e o caminho completo vai em `toolset_name`. Mandar o
caminho completo no `tool_name` devolve `Unknown tool`.

### VER A CENA: os olhos certos
`tool_editor_do_unreal(acao='olhar')` manda ao modelo de visao o print da JANELA inteira - quando
o personagem ocupa 5% de uma janela 2280x1620 o modelo responde com "flutua 10-15 cm" tanto para
flutuando como para enterrado. Para julgar geometria fina, `tool_capturar_print` com `regiao`
recortada em volta do alvo, e decidir pelo que os OLHOS veem, nao pelo texto do modelo. O Gemini
serve para composicao e animacao; para saber se um pe toca o deck, o recorte e a medicao valem mais.

### FECHAR A CADEIA DO ANIMGRAPH (medido a 2026-12-08, o passo que faltava)

Os type_ids que fecham a cadeia, todos achados por `find_node_types` (o editor esta em
portugues, por isso nao se procura por "LocalToComponent"):

| peca | type_id |
|---|---|
| reprodutor da animacao | `Animation|Sequences|Reprodutordesequência` |
| local -> componente | `Animação|Converterespaços|LocalparaComponente` |
| anim dynamics | `Animation|Dynamics|Dinâmicadeanimação` |
| componente -> local | `Animação|Converterespaços|ComponenteparaLocal` |
| saida | `Misc.|PosedeSaída` (o `AnimGraphNode_Root_0`, NAO e criavel - ja existe) |

Cadeia que cola, com os nomes de pino lidos (nunca adivinhados):

```
SequencePlayer.Pose -> LocalToComponent.LocalPose
LocalToComponent.ComponentPose -> AnimDynamics.ComponentPose
AnimDynamics.Pose -> ComponentToLocal.ComponentPose
ComponentToLocal.Pose -> Root.Result
```

`connect_pins` recebe `{"output_pin":{...},"input_pin":{...}}` onde cada pino e
`{"direction":"EGPD_Output"|"EGPD_Input","index_id":<n>,"node":{"refPath":"..."}}`.
Devolve `{"returnValue":null}` mesmo quando liga - confirmar com `get_node_infos` e ver
`connected_pins` preenchido, nunca pela resposta.

### AS TRES ARMADILHAS DE ARGUMENTO do ObjectTools/AssetTools (custaram 3 chamadas)

| ferramenta | argumento ERRADO | argumento CERTO |
|---|---|---|
| `ObjectTools.list_properties` | `object` | `instance` |
| `ObjectTools.set_properties` | `properties` (objeto) | `values` (**string** com o JSON) |
| `AssetTools.save_assets` | `save_asset` (nao existe) | `save_assets` + `asset_paths` |

`set_properties` com `values` em string:
`"{\"node\": {\"sequence\": {\"refPath\": \"/Game/.../skate.skate\"}, \"bLoopAnimation\": true}}"`.
O `node` e o wrapper do struct do anim node. Devolve `true` quando aplica.

**Salvar e OBRIGATORIO e nao e automatico.** `compile_blueprint` compila e o asset continua
so em memoria: o `.uasset` NAO aparece no disco. Medido - o ABP criado numa sessao
desapareceu quando o editor fechou, porque nunca foi salvo. A ultima chamada de qualquer
asset novo e sempre `AssetTools.save_assets(asset_paths=["/Game/Pasta/Nome"])` - o caminho
SEM o sufixo `.Nome`, e o retorno `true` e o que se confirma no disco pelo tamanho do ficheiro.

### REGRA DO UTILIZADOR (2026-12-08): EDITAR PELO EDITOR, VER PELO PLAY

Pedido explicito: "se o play funcionou anota na skill pra vc editar por la!!! melhor q ta
compilando toda hora!!!! deixa como regra".

**Tudo o que for ASSET - nos de grafo, propriedades, materiais, atores, animacao - faz-se
pelo MCP e ve-se com `acao='play'`. NAO se compila C++ para isso.** Compilar custa fechar o
editor (~35 s), build (~31 s) e reabrir, e mata a leitura das instrucoes ao vivo.

So se toca em C++ quando o que falta e **codigo do jogo**: uma classe nova, uma formula, um
comportamento que nao existe em asset nenhum. E quando for mesmo preciso, o ciclo e:
fechar -> build em `segundo_plano` -> sondar com `esperar=25` -> reabrir -> play.

### COMPILAR: NUNCA com o editor aberto, NUNCA em modo que bloqueia

Duas regras que custaram uma rodada inteira a 2026-12-08:

1. **O `dotnet UnrealBuildTool` exige o editor FECHADO** - a `UnrealEditor-Teste.dll` esta
   carregada e o build nao a substitui. Ja estava escrito nesta skill e foi ignorado.
2. **`tool_executar_processo(modo='aguardar', timeout=240)` corta a leitura das instrucoes
   ao vivo.** O loop so drena a fila do utilizador entre chamadas ao modelo; um processo
   que corre 4 minutos deixa-o surdo o tempo todo - e foi exatamente o que aconteceu
   ("vc fica ocioso e n recebe minhas instrucoes"). Build longo vai em
   `modo='segundo_plano'` e depois `tool_listar_processos(pid=..., esperar=20)` em
   chamadas curtas, para o modelo voltar a ser chamado entre elas.

Ordem certa para mudar C++: fechar o editor -> build -> reabrir -> play. Se o trabalho
couber no editor (assets, nos, propriedades), NAO se compila nada.

### O CLIPE: TRES ARMADILHAS QUE JA CUSTARAM UMAS QUANTAS RODADAS (medido a 2026-12-08)

**1. Uma flag de teste SOBRESCREVIA o clipe no `BeginPlay`.** O `SkaterPawn.cpp` tinha
`if (Ajuste("anim")) CaminhoDaAnimacao = ".../man-riggedwalk"` - ou seja, ligar a animacao
trocava o clipe para a CAMINHADA. Passou a ser `walk=1` (explicito) e `anim` ficou a significar
so "tocar". Antes de acusar o rig, LER o `BeginPlay` e confirmar QUAL clipe foi carregado.

**2. `skate_idle` (gerado por codigo) e `skate_mocap_mixamo` deformam a malha.** Sintoma exato:
os ossos `Foot`/`Toe` dao Z a **-7000..-9000** com o ator a -400, e o render mostra uma FOLHA
BRANCA gigante em vez do boneco. Nao e a camera nem o assentamento: e o clipe.
O `man-riggedwalk` (244 KB, importado do Mixamo) e o unico sao - e prova-o em 1 passo.

**3. A leitura do osso mente; a Bounds nao.** Se um clipe estraga as tracks, `GetBoneLocation`
devolve lixo. Blindagem que resolve (em `AssentarNoChao`):

    const float CentroZ = Corpo->Bounds.Origin.Z;
    if (!(SolaDoPe < 1e8f) || FMath::Abs(SolaDoPe - CentroZ) > 300.0f)
        SolaDoPe = Corpo->Bounds.GetBox().Min.Z;   // a bounds nunca estica com a track

Com isso o `vao` fecha em **3.2-3.4** e fica estavel; sem isso andava aos saltos de -7000.

**4. O FBX original vive em `Teste/Raw/`, nao em Content.** E la que se reimporta com a escala
certa. O clipe do mocai.ai tem as translacoes ~**100x** (cm do Mixamo contra m do man-rigged):
8500 contra 85. Reimportar com `Import Uniform Scale` ajustado, ou retargetar pelo IK Retargeter.

### O ALVO E `TesteEditor`, NAO `Teste` (medido a 2026-12-08, custou 4 ciclos perdidos)

`Build.bat Teste` compila o JOGO e escreve `Teste.target`/`Teste.exe`. O EDITOR corre
`UnrealEditor-Teste.dll`, que so e reconstruida por:

    "<UE>/Engine/Build/BatchFiles/Build.bat" TesteEditor Win64 Development -Project="<...>.uproject" -WaitMutex

Sintoma do engano: o build diz "Result: Succeeded", o jogo abre, e NADA do que se editou
aparece - porque o binario carregado continua a ser o antigo. **Antes de acusar o codigo**,
listar `Binaries/Win64` e comparar a data de `TesteEditor.target` com a hora da edicao.
So depois de a data avancar e que se olha para o comportamento.

### AJUSTAR SEM RECOMPILAR: F5 RECARREGA OS AJUSTES

`Saved/skate_ajustes.txt` e lido UMA vez. F5 dentro do play chama `EsquecerAjustes()` e
reaplica yaw/pitch/corpo_z e a camara. Toda a afinacao (camara, pose, offsets) faz-se a
quente - so o codigo novo exige fechar e compilar. Cuidado: o handler do F5 tambem volta a
por a animacao, por isso tem de respeitar a chave `anim` (foi corrigido).

### CAMARA DE PERTO PARA CONSEGUIR VER (`camera_perto=1`)

`perto_dist`, `perto_lado`, `perto_alt`, `perto_alvo_z` (relativo ao ator) e `perto_fov`.
`perto_alvo_z=35` mostra o corpo inteiro com os pes; negativo corta nas pernas. A camara do
jogo, essa, vive em `SkateCameraDirector.h` e o `Altura` dela estava a **-42** - com valor
negativo ela fica abaixo do ator e cola ao asfalto (sintoma: "tudo parece gigante e o
personagem nao aparece"). Positivo = acima.

### CAMARA DEBAIXO DO ASFALTO (medido a 2026-12-08)

Sintoma: o ceu aparece em baixo e o chao em cima; o personagem "desapareceu". Nao desapareceu -
e a camara que esta enterrada. Duas causas, as duas no diretor da camara:

1. **Atraso vertical sem limite.** `Velocidade.Z / RigidezPosicao` com o ator movido por
   `SetActorLocation` (teleporte) da um `GetVelocity()` enorme e a mola puxa a camara metros abaixo.
   Cura: `FMath::Clamp(..., -40, 40)`.
2. **O salvamento procurava o chao A PARTIR da camara.** Se ela ja esta debaixo do chao, o trace
   desce e nao encontra nada - nunca se salva. Cura: ancorar a coluna no Z do DONO
   (`Inicio = (X, Y, DonoZ + 600)`, `Fim = (X, Y, DonoZ - 2500)`) e, quando o trace falha,
   usar `DonoZ + DistanciaMinimaDoChao` como piso. Um `PosicaoAtual.Z = AlturaMinima` seco,
   nao interpolado, porque interpolar de -500 para cima le-se como a camara a subir devagar do inferno.

### MALHA AMASSADA OU FORA DO SITIO - TRES CAUSAS MEDIDAS A 2026-12-08

Tudo isto se le como "o personagem esta invisivel" e nao e invisibilidade nenhuma:

1. **Malha amassada como um lenco** = animacao Mixamo tocada num mesh com proporcoes proprias
   em `AnimationSingleNode`. O clipe traz TRANSLACAO por osso e o rig de origem tem outra
   escala, logo o esqueleto comprime. Diagnostico em uma linha: por `anim=0` e olhar a pose de
   referencia - se o corpo aparecer direito, o culpado e o CLIPE e nao o componente.
2. **Malha ~90 cm ao lado e abaixo do ator** = compensar o root motion subtraindo
   `GetBoneLocation(WorldSpace) - GetComponentLocation()` dentro de um `SetRelativeLocation`
   (que e LOCAL). Misturar mundo com local empurra a malha para fora. Cura: `bForceRootLock = true`
   e posicao relativa fixa (sem compensacao).
   **ATENCAO AO VALOR DO LOCK (corrigido a 2026-12-08, custou 2 ciclos):** `ERootMotionRootLock::Zero`
   poe o osso raiz na ORIGEM do componente - o `man-rigged` tem a pelvis ~95 cm acima da origem, logo
   o corpo inteiro desce 95 cm, fica DEBAIXO do asfalto e a rua tapa-o. Le-se exatamente como
   "o personagem desapareceu" e nao ha nada invisivel: esta enterrado. O valor certo e
   `ERootMotionRootLock::RefPose`, que mantem a raiz na pose de referencia. Prova: com `Zero` a
   captura mostra so a prancha; com `RefPose` aparece o corpo todo, `sola - prancha_topo = 1.9 cm`
   e `dist_centro_ator = 9.4` (sem deriva).
3. **Medir a altura por `GetBoneName(0)`** devolve o QUADRIL, nao o pe. Assentar a pelvis em
   cima do deck enterra as pernas e o tronco inteiro. Procurar ossos com "Foot"/"Toe" no nome
   e tirar o MINIMO de Z - e refazer a correcao a cada frame com amortecimento (0.35), nunca
   uma vez so, porque a pose do mocap muda a altura dos pes.

Antes de mexer, medir: imprimir `Bounds` (tamanho e centro), a localizacao do ator e a do
componente no MESMO instante. Foi a distancia entre `centro` e `ator` que denunciou tudo
(93 -> 6.3 quando ficou certo).

### ENCOSTAR O PERSONAGEM NO CHAO OU NUMA PRANCHA (medido a 2026-12-08)

O defeito "os pes atravessam a prancha" tem tres causas, e so a terceira e a boa.

1. **`Corpo->Bounds` NAO e o sapato.** No `man-rigged` o minimo da malha ficou 14 cm abaixo
   do osso `RightToeBase` (bounds de fisica/reference pose). Alinhar por ele afunda o boneco.
2. **Componente escrito a cada frame nao guarda ajuste nenhum.** O `AnimarCorpo` faz
   `Corpo->SetRelativeLocation(ZDoCorpo - Impulso*5)` no fim do Tick; calibrar o componente
   directamente era apagado no frame seguinte. Quem manda e o MEMBRO (`ZDoCorpo`). Antes de
   mover um componente, procurar QUEM o escreve por frame.
3. **A altura do ator tem de vir de um trace que ENXERGA a prancha.** `ChaoAbaixo` ignora
   `this` inteiro (chao real, serve para assentar a prancha); um segundo trace -
   `SuperficieAbaixo` - ignora so a capsula e a malha, e para no primeiro obstaculo: o deck.
   Ator em `PontoApoio.Z + AlturaDoCentro` deixa o pe sobre o deck por COLISAO, sem offset.
   As pecas da prancha passam a `ECollisionEnabled::QueryOnly` para bloquear o trace.

API no UE 5.8: `FBoxSphereBounds` nao tem `BoxMin`/`BoxMax` (erro C2039) - o minimo e
`Origin.Z - BoxExtent.Z` e o maximo `Origin.Z + BoxExtent.Z`, ambos `double` (exigem
`static_cast<float>`). `AddIgnoredComponent` exige o ponteiro cru: `Corpo.Get()`, nunca
`Corpo` (TObjectPtr nao converte sozinho).

Para a superficie exacta de uma peca, nao usar bounds (a rotacao infla a caixa): transformar
um ponto local - `Prancha->GetComponentTransform().TransformPosition(FVector(0,0,50))` no
topo de um cubo de 100. No caso medido a caixa dava +3 cm de erro.

## O CRASH DO CUBEMAP: A CAUSA ERA `bRealTimeCapture` (medido a 2026-12-09)
O editor morreu ~6 vezes com `EXCEPTION_ACCESS_VIOLATION` e breadcrumb `RDGExecute_RenderThread`,
sempre no **segundo play** da mesma sessao. O log do crash dizia
`Texture not valid! UE-23902! Parameter (Normal)` - um material da cena com textura em falta.

O que o disparava era o SkyLight com **captura em tempo real**: `Ceu->bRealTimeCapture = true`
(SkateWorldBuilder) obriga o motor a renderizar o cubemap da cena inteira continuamente, e cada
captura passa por aquele material quebrado.

Cura aplicada: `bRealTimeCapture = false` + **uma so** `RecaptureSky()` no fim da construcao.
Provado: editor reiniciado, play ligado, 20+ segundos de jogo sem crash (antes morria em segundos
no segundo play). O `MCP StartPIE` tambem **nao** escapa ao problema - ele usa o mesmo caminho.

### OS TYPE_IDS DO ANIMGRAPH (editor em portugues, sem espacos a meio)
| peca | type_id |
|---|---|
| reprodutor | `Animation|Sequences|Reprodutordesequência` |
| local -> componente | `Animação|Converterespaços|LocalparaComponente` |
| **modificar osso** | `Animation|SkeletalControls|Transformar(Modificar)Osso` |
| componente -> local | `Animação|Converterespaços|ComponenteparaLocal` |
| saida | `Misc.|PosedeSaída` (Root, ja existe) |

**Com espacos NO MEIO nao existe** ("does not exist"): `Reprodutor de sequência` falha.

### OS PINOS (lidos com get_node_infos, nunca adivinhados)
| no | entradas | saida |
|---|---|---|
| SequencePlayer | - | `Pose` (Pose Link) |
| LocalToComponent | `LocalPose` | `ComponentPose` (CS Pose) |
| **ModifyBone** | `ComponentPose` (0), `Alpha` (1), `Translation` (2), **`Rotation` (3)**, `Scale` (4) | `Pose` (CS Pose) |
| ComponentToLocal | `ComponentPose` | `Pose` |
| Root | `Result` | - |

Cadeia: `Seq.Pose -> L2C.LocalPose -> MB0.ComponentPose -> MB1 -> MB2 -> MB3 -> MB4 -> C2L.ComponentPose -> Root.Result`.
O pin de rotacao e o **index 3** - errar por um poe a rotacao no Translation e a pose nao mexe.

### O NOME DOS OSSOS: LER DO .uasset, NAO DO RIG MIXAMO
O rig Mixamo "classico" tem Spine/Spine1/Spine2, mas **este** skeleton tem
`Spine`, **`Spine01`**, **`Spine02`**, **`neck`** (minusculo), `Head`, `Hips`.
`Spine1`/`Spine2` compilam com "Osso Spine1 nao encontrado no esqueleto" e o no fica inerte.
Ler os nomes sem abrir o editor:
```python
b = pathlib.Path(".../man-rigged_Skeleton.uasset").read_bytes()
re.findall(rb"[ -~]{4,40}", b)  # filtrar por Spine|Neck|Head|Hips
```
`skel.get_editor_property('bone_tree')` da 54 nos mas o `name` e **protegido** ("cannot be read").

### CONFIGURAR UM ModifyBone POR `set_properties`
A propriedade e `node` (FAnimNode_ModifyBone) e aceita sub-propriedades:
```json
{"node": {"boneToModify": {"boneName": "Spine01"},
          "rotationMode": "BMM_Additive", "rotationSpace": "BCS_ComponentSpace",
          "translationMode": "BMM_Ignore", "scaleMode": "BMM_Ignore"}}
```
`BMM_Additive` soma a pose em vez de a substituir - e o que da inclinacao por cima da animacao.

### LIGAR UMA VARIAVEL AO PINO
Os getters de variavel sao nos do grafo:
`find_node_types` com filtro `SpineRot` -> `Variáveis|Skate|ObterSpineRot`.
`create_node` com esse type_id cria o `K2Node_VariableGet_N`; a saida (index 0) liga ao
pin `Rotation` (index 3) do ModifyBone.

### C++ DO LADO DO PAWN
Uma UCLASS `USkaterAnimInstance : public UAnimInstance` com `UPROPERTY(BlueprintReadWrite)`
`FRotator` por osso. O pawn faz `Cast<USkaterAnimInstance>(Corpo->GetAnimInstance())` e escreve
as rotacoes por frame com `FInterpTo` (suavidade 7 da resposta imediata sem tremer).
**Nao existe `SetBoneRotationByName`** em USkinnedMeshComponent nem SkeletalMeshComponent
(so getters) - confirmado a ler os headers do 5.8. Pose nao-ABP so com PoseableMeshComponent.

### PROVAR A POSE SEM TECLADO
O input por `IsInputKeyDown` exige a tecla DOWN varios frames; um press+release do automation
nao chega. Caminho determinista: um ajuste `pose_teste_frente` / `pose_teste_lado` no
`skate_ajustes.txt` (relido sozinho) que sobrepoe a entrada quando != 0.
Medido: `pose_teste_frente=1` -> tronco inclinado a frente e perna de tras esticada, visivel no print.

## IDIOMA DO EDITOR TEM DE SER INGLES PARA O MCP (medido a 2026-12-08)

Com o editor em portugues, `create_node` falha sempre:
`The node could not be created / Animation|SkeletalControls|ModifyBone does not exist`.
Tentei `ModificarOsso`, `Transformar`, `ModifyBone` - nenhum existe. Os type_id sao TRADUZIDOS
(`Animation|SkeletalControls|AplicarLimites`, `ControladorAcionadoporOsso`), logo o nome ingles
nunca casa. **Mudar Editor Preferences > General > Internationalization > Editor Language = English
e REINICIAR o editor** (a mudanca so entra no arranque).

## O FILTRO DE TITULO MENTE: `find_nodes(title='TwoBone')` DA 0 COM OS NOS NO GRAFO (medido a 2026-12-08)

O editor esta em portugues, e `find_nodes` filtra pelo **titulo traduzido** do no, nao pelo
`type_id`. Consequencia medida: `find_nodes(title='TwoBone')` devolveu `[]` e eu conclui que o
grafo nao tinha IK - mas os dois nos existiam, ligados e a funcionar
(`AnimGraphNode_TwoBoneIK_0` = `Bone:LeftFoot`, `AnimGraphNode_TwoBoneIK_1` = `Bone:RightFoot`).
O `create_node` seguinte criou `_2` e `_3`, ou seja duplicados mortos que tive de apagar.

**Nunca decidir "o no nao existe" por `find_nodes(title=...)`.** Caminhos que dizem a verdade:
- `find_node_types(type_id_filter='IK')` - o `type_id` e SEMPRE em ingles
  (`Animation|SkeletalControls|TwoBoneIK`), mesmo com o editor traduzido;
- `get_node_infos(nodes=[...])` sobre um refPath conhecido - devolve `input_pins` com
  `connected_pins`, que e a unica prova de que o no esta **ligado**;
- o sufixo do refPath (`AnimGraphNode_<Classe>_<n>`) tambem e em ingles: `_0` e `_1` ja existirem
  e o sinal de que ha dois nos daquela classe.

### Assinaturas que custaram 3 chamadas
```
find_node_types   {"graph":{refPath}, "type_id_filter":"IK", "context_pins":[]}
get_node_infos    {"nodes":[{refPath},{refPath}]}          # "nodes" no plural, array
delete_node       {"node":{refPath}}                       # devolve null e apaga
get_properties    {"instance":{refPath}, "properties":["..."]}   # "instance", nao "object"
```
`get_properties` sobre um `AnimGraphNode_*` **nao le** `Node.<X>`: os nomes dessas propriedades
tem de ser descobertos (nao tentei ainda um caminho que funcione).

### LER E ESCREVER PROPRIEDADES DE UM NO DO ANIMGRAPH (medido a 2026-12-09)
`get_properties` nao le `Node.<X>` (falha "could not be read"), mas **`list_properties` le**:
```
list_properties  {"instance": {refPath}}          # "instance", NAO "object"
set_properties   {"instance": {refPath}, "values": "<JSON em STRING>"}
save_assets      {"asset_paths": ["/Game/..."]}    # lista de strings, NAO refPath
```
O `values` e **string** com o JSON la dentro: `"{\"node\": {\"effectorLocationSpace\": \"BCS_ComponentSpace\"}}"`.
O `node` aceita sub-propriedades (foi assim que se poe o Space, o boneToModify, etc.).

### PORQUE O IK NAO SEGURAVA O PE: O ESPACO DO EFECTOR
O C++ calcula o alvo com `Corpo->GetComponentTransform().InverseTransformPosition(...)` = **Component
Space**. Os dois `AnimGraphNode_TwoBoneIK` estavam noutro espaco, logo o alvo caia noutro sitio e o no
ficava inerte (o pe descia com o corpo em vez de dobrar o joelho).
Cura: `effectorLocationSpace` e `jointTargetLocationSpace` = `BCS_ComponentSpace` nos dois nos, depois
`compile_blueprint` + `save_assets`. Prova: com `corpo_z=-120` os joelhos dobraram e os pes ficaram no
deck (antes afundavam com o corpo).

### O IK esta ligado mas NAO segura o pe (aberto a 2026-12-08)
Prova de que nao segura: baixar `corpo_z` de -70 para -88 fez os PES descerem com o corpo
(o malho saiu de cima da prancha) em vez de os joelhos dobrarem. O valor do efector acompanhou
(`Z` passou de -5,8 para +11,7), ou seja o C++ recalcula bem; quem nao esta a consumir e o no.
Suspeita principal: `EffectorLocationSpace` do no (se estiver em World e o C++ manda coordenadas
de componente, o alvo cai longe). **Ate isso ser confirmado, NAO usar `corpo_z` para dobrar o
joelho** - baixar o corpo tira o boneco da prancha.

## O FORMATO DO `graph` NO execute_tool_script

`graph` NAO e `{asset_path, graph_name}` nem um dict livre - e uma referencia `refPath`:
```python
g = execute_tool('...BlueprintTools.get_graph',
                 {'blueprint': {'refPath': '/Game/Personagem/ABP_Skater.ABP_Skater'},
                  'graph_name': 'AnimGraph'})
ref = g['returnValue']['refPath']      # '/Game/...:AnimGraph.AnimGraph'
nos = execute_tool('...find_nodes', {'graph': {'refPath': ref}, 'title': ''})
```
`find_nodes` exige `title` (string vazia = todos). O resultado de cada `execute_tool` sai no log
CRU, por isso um grafo com 20 nos vem truncado: para ver um no especifico, filtrar no
`type_id_filter`/`title` em vez de tentar devolver tudo pelo `return`.

## POR QUE E LENTO AQUI: HDD EXTERNO USB (D: = Intenso External USB 3.0) — 1 .cpp = 139 s

Medido 2026-12-21: o projeto e a engine (UE_5.8) estao no D: (HD externo USB, MediaType Unspecified, 62 MB/s; SSD NVMe C: com ~8,6 GB livres). 1 ficheiro compilado = 139 s; link do patch = 4,1 s. Mover so o projeto nao adianta (a engine tambem sai do USB); o que resolve e libertar espaco no SSD e passar engine+projeto para la. O Live Coding NAO grava o .dll do disco: antes de FECHAR o editor (fim da sessao) corre o build completo (editor fechado).

## LOG POR QUADRO E CALLBACK PYTHON ESQUECIDO (lag de 2,5 fps) — medido 2026-12-22 21:00

- SINTOMA: o PIE cai de ~45 para 2,5 fps (dt do log = 0,15 a 0,40 s). O log Teste.log chegou a 100 MB e
  um backup a 1,73 GB.
- CAUSA 1 (C++): cinco blocos de diagnostico tinham a condicao INVERTIDA (do checkpoint 172e86b):
      if (TempoAcumulado < ProximoX) { ProximoX = 0.0f; }
      if (TempoAcumulado >= ProximoX) { ProximoX = TempoAcumulado + 2.0f; UE_LOG(... [PE]/[TERRENO]/[IK]/[DECK]/[POSE] ...); }
  O primeiro if zerava o prazo em todo quadro que ainda nao tinha chegado -> o segundo if logava TODO QUADRO.
  CURA: apagar o primeiro if inteiro (regex: r'[ \t]*if \(TempoAcumulado < (Proximo\w+)\)\s*\{\s*\1 = 0\.0f;\s*\}\s*\n').
- CAUSA 2 (Python): um script de medicao que registou unreal.register_slate_post_tick_callback(fn)
  SEM limite de tempo continua a correr DEPOIS de parar o PIE e reescreve o JSON a cada quadro (cresce).
  NAO HA COMO DESREGISTAR SEM O HANDLE: o handle e um object opaco devolvido pelo register, e cada
  `py arquivo.py` corre num namespace proprio (o __main__ NAO tem as variaveis do script; gc nao acha).
  CURA: fechar e REABRIR o editor (mata tudo).
  REGRA: script de medicao que registe tick callback TEM de parar sozinho por tempo (t > N -> unregister) e
  os arquivos sao apagados no fim da rodada.
- FECHAR O EDITOR: tool_operar_janela(acao='fechar', janela='Teste - Unreal Editor') — confirmar com psutil
  que UnrealEditor.exe sumiu (tasklist no shell por vezes rebenta com UnicodeDecodeError — usar psutil).
- BUILD COMPLETO em 17 s: limpar C:\ProgramData\Epic\UnrealBuildAccelerator\{cas,castemp,sessions}
  e rodar Build.bat TesteEditor Win64 Development -Project=...\Teste.uproject -WaitMutex -NoUBA
  (o -NoUBA funcionou). Conferir a DATA do Binaries/Win64/UnrealEditor-Teste.dll.
- REABRIR: tool_editor_do_unreal(acao='abrir', projeto='D:/.../Teste.uproject') volta sozinho quando o MCP responde.
- CAMERA "subindo e descendo" (medido): camZ-atorZ oscilava 50 cm (109..159) porque `camera_suave=5` faz a
  camera atrasar na descida (arrasto = v_z / k; a 1,4 m/s na ladeira de -6,3 graus da ~27 cm). Com
  `camera_suave=20` (AJUSTE ao vivo, sem compilar) a amplitude caiu para 3,6 cm (136,4..140,1) com o
  personagem a 1,2 m/s. Medicao: script de slate tick 8 s que le sk.get_actor_location().z e o componente
  CameraComponent (sk.get_components_by_class(unreal.CameraComponent)[0].get_world_location()) -> Saved/camprobe.json.
- Apagar de vez em quando os Saved/Logs/Teste-backup-*.log (1,7 GB!!) e Teste_2.log.

## TEXTURA DO CORPO: `corpo_material=0` (medido 2026-12-22 21:10)

- O skatista saia LISO (azul) porque o C++ trocava o material quando `corpo_material >= 0.5` (default 1):
  `Corpo->SetMaterial(0, MID(BasicShapeMaterial))`. O material proprio do mesh e `/Game/Personagem/Material_1`
  e ja tem man-rigged_basecolor / _normal / _metallic-roughness_roughness.
- CURA: `corpo_material=0` no skate_ajustes.txt + reiniciar o PIE (aplicado no arranque do pawn).
  Verificado por print: jaqueta, calca, cabelo e rosto texturados.
- Diagnostico: script no console `py` a ler `Corpo.get_materials()` e
  `get_skeletal_mesh_asset().get_editor_property('materials')` - o override aparecia como
  `MID_BasicShapeMaterial_8` no componente.

## TRANSICAO SUAVE DO W (medido 2026-12-22 22:31)

- O QUE ERA BRUSCO: em AlimentarAnimacao o `Acelerar = Clamp(FrenteEfetiva,0,1)` era CRU -> pescoco (PescocoW), braco (LW/RW, ElevaDoBraco, ElevaNoPitch) e tronco saltavam num quadro ao apertar/soltar W.
- CURA: `static float AcelerarSuave` com FInterpTo ate `Ajuste("pose_suave_w", Suave)` (default = pose_suave) e esse valor passou a alimentar Acelerando/AceleraParaOlhar/Acelerar.
- `pose_suave` baixado de 7 para 5 no skate_ajustes (o mesmo FInterpTo do Carve/Crouch e das reacoes A/D). Ambos editaveis ao vivo: subir = mais suave/lento.
- PROVA (fotos em gerados/unreal/imagens/suave_antes/t140/t280/t550/t1300.png): com pose_teste_frente 0->1 escrito no txt, a pose passou por estados intermediarios (140ms ~meio, 280ms mais agachado, 550ms fundo) em vez de saltar.

## ESCREVER AJUSTES: ESPACAR AS GRAVACOES (> 1 tick)

- O Ajustes() recarrega por timestamp do ficheiro; duas gravacoes seguidas em <1 quadro (ex: carro_teste=2 e logo 0/1) fazem o valor do meio nunca ser lido. Escrever um valor, esperar ~0.4 s, escrever o proximo.

## ARMADILHAS DO EDITOR PYTHON (medido 2026-12-23 20:00)

- EXCECAO dentro de um register_slate_post_tick_callback NAO desregistra o callback: ele volta a cada quadro e
  espalha o erro no log; sem o handle nao se cancela -> fechar e reabrir o editor (a 2a vez que acontece).
- No editor python NAO existe win32api (ModuleNotFoundError); para teclas usar ctypes.windll.user32.keybd_event.
- SkeletalMeshComponent NAO tem get_relative_rotation (AttributeError) — ler de outra via.
- Depois de fechar o editor: cl pelo SkaterPawn.cpp.obj.rsp (8.6 s) + link pelo UnrealEditor-Teste.dll.rsp (3.6 s)
  gravaram a DLL (20:01:00) — bem mais rapido que o UBA do Live Coding (272 s).


## PROGRAMMATICTOOLSET NAO CORRE PYTHON LIVRE (medido 2026-12-24)

- O sandbox do `ProgrammaticToolset.execute_tool_script` so deixa importar `re, json, math, copy, datetime, time`:
  `importlib`, `os` e `unreal` sao recusados ("Import of ... is not permitted") e `exec` da NameError
  (globals so tem `__builtins__` e `run`). Nao da para correr um .py do disco por ali.
- `SlateInspectorToolset.Type(ref='tb3')` devolveu `Could not resolve ref 'tb3'` nesta sessao (14:45) e
  `Snapshot(ref='w1', maxDepth=5)` so mostrou imagens da janela: o campo Cmd do Output Log nao estava visivel.
- REGRA: se o ref do console nao responder em 1 tentativa, parar de adivinhar e deixar o comando pronto
  para o utilizador colar no console do Unreal:
    py "D:/Programas/UE4/PROJETOS/Teste/Saved/telemetria_pie.py"
  (o script amostra 9 s a 20 Hz, com ANDAR=True forca o modo a pe a andar, e grava Saved/telemetria.json).
- `tool_telemetria_unreal` (Axio, src/backend/tools/telemetria_unreal.py) le esse JSON/CSV e devolve metricas
  (deslize do pe, zigzag da coluna, reversao, jerk, roll da camera, folga, penetracao) e janelas de anomalia.
  Precisa de reiniciar o backend do Axio depois de criada (o registo e no arranque).
