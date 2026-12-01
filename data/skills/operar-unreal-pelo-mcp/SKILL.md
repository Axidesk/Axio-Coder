---
name: operar-unreal-pelo-mcp
description: Move, le e edita atores no Unreal Editor pelo MCP oficial da Epic com os nomes exatos das ferramentas, sem gastar chamadas a descobrir. Usar sempre que um agente (ou eu) tiver de mexer em objetos da cena do Unreal.
---

# Operar o Unreal Editor pelo MCP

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

## O cursor agora e desenhado pelo servidor, nao pelo Electron

Medido a 2026-11-30, depois de tres rodadas a perseguir o defeito errado: o ponteiro e
pintado por `src/backend/services/overlay_nativo.py`, no proprio processo do Flask. Uma
janela em camadas por agente (`WS_EX_LAYERED | WS_EX_TRANSPARENT | WS_EX_TOPMOST`), o pino
e o nome desenhados com PIL e enviados por `UpdateLayeredWindow`. Nao ha IPC, nao ha
renderer, nao ha `require`.

`cena.publicar()` chama `overlay_nativo.desenhar(cursores, janela)` e, quando ele devolve
True, manda a ponte do Electron esconder a janela dela (`visivel=False`). Se o nativo
falhar, cai no caminho antigo. O rastreio regista `nativo: desenhou=true|false`, logo uma
linha diz se pintou.

Coordenadas: `base + cursor_normalizado * largura`, com `janela` vinda de
`_caixa_do_hwnd` e os cursores relativos a JANELA INTEIRA (nao ao viewport - a MOLDURA ja
foi aplicada em `_ponto`). DPI: os dois lados sao lidos no mesmo processo, por isso a
escala cancela quer o processo seja DPI-aware quer nao.

ARMADILHA MEDIDA ao construir isto: `CreateWindowExW` com um `lpfnWndProc` de Python
rebentava com **access violation** (o Win32 chama o callback durante a criacao, a partir de
uma thread sem message pump). A cura e passar o endereco do proprio `DefWindowProcW` como
`lpfnWndProc` (`_WNDPROC(ctypes.cast(_user32.DefWindowProcW, ctypes.c_void_p).value)`) -
sem callback de Python, sem crash.

Provado a 2026-11-30 com uma sonda de 3 pinos: os tres apareceram sobre o viewport, com a
cor e o nome, e nenhuma excecao.

### O pino existe mas esta ESCONDIDO - e o `desenhar` mentia que sim

Medido a 2026-12-01, depois de o rasto dizer "649 publicacoes, 649 desenhou=True" e o
utilizador continuar a nao ver nada. Duas causas somadas:

1. `UpdateLayeredWindow` **nao mostra** uma janela escondida - pinta-a e cala-se. Como
   `cena.dispersar()`/`limpar()` a esconde no fim de cada rodada, a janela REAPROVEITADA
   ficava escondida para sempre e cada pintura seguinte caia no vazio.
   Cura: `if not IsWindowVisible(hwnd): ShowWindow(hwnd, SW_SHOWNOACTIVATE)` antes de
   pintar. A janela nova (a primeira de sempre) aparecia; era a reutilizada que nao.
2. `desenhar` devolvia `True` no fim sem olhar ao resultado de `UpdateLayeredWindow`, por
   isso o rasto dava 100% de sucesso com a tela vazia. Cura: `_pintar` devolve o BOOL do
   `UpdateLayeredWindow` e `desenhar` devolve False quando alguma pintura falha.

Como se olha para isto sem confiar no codigo: `overlay_nativo.estado()` devolve, por
janela, `vivo`, `visivel` (IsWindowVisible) e a caixa que o Win32 reporta; sai no fim do
`tool_cena_do_unreal(acao='tela')`. E o CONTEUDO prova-se com `PrintWindow(hwnd, mem, 2)`
(PW_RENDERFULLCONTENT) + `GetDIBits` - no caso medido deu o pino verde e o chip "Axio".

ARMADILHA: `tool_capturar_print` e o `ImageGrab` do PIL **nao apanham janelas em camadas**
nos testes feitos aqui - a imagem sai sem o pino mesmo com ele a vista na tela. Um print
sem pino NAO prova que ele nao esta la; quem prova e o `estado()` mais o `PrintWindow`.

## Se o cursor nao aparecer: o que a janela do Axio esconde

Antes de investigar codigo, lembrar que o **processo principal do Electron** nao reinicia
com Ctrl+Shift+B nem com `tool_reiniciar_interface` (que recarrega a janela e o Flask).
`tool_diagnosticar_execucao` le o arranque REAL de cada processo: se o `electron.exe` tem
horas e o `overlay.js` foi editado ha minutos, o codigo que corre e o antigo. Isso ja nao
impede o cursor - ele vive no Flask - mas explica qualquer alteracao no overlay Electron
que pareca nao ter efeito.

## Por a camera onde se quer ver

`EditorToolset.EditorAppToolset`:

| ferramenta | argumentos |
|---|---|
| `GetCameraTransform` | `{}` -> location, rotation (pitch/yaw/roll) |
| `SetCameraTransform` | `{"transform":{"location":{x,y,z},"rotation":{pitch,yaw,roll},"scale":{x:1,y:1,z:1}}}` |

**O `transform` tem de vir ENVOLVIDO**: mandar `location`/`rotation` na raiz devolve
"input param transform is required ... but is missing" e o schema inteiro.
A resposta e `{"returnValue":null}` mesmo quando aplica - confirmar com um novo
`GetCameraTransform`, nunca pela resposta.

Medido a 2026-11-30: com a camera a 92 mil unidades da origem, o ponteiro dos agentes
desenhava a 1600 unidades dela, no meio do ceu vazio - parecia nao existir.

## O log do Unreal diz porque uma chamada falhou

`src/backend/services/unreal_log.py` le `<projeto>/Saved/Logs/<Projeto>.log` (a pasta vem
do `.uproject` na linha de comando do processo UnrealEditor, por psutil) e devolve so as
linhas novas com `Error`/`Warning`, agrupadas. O `tool_mcp` anexa-as sozinho a resposta
quando o servidor e o Unreal - e assim que se ve um "has been destroyed" ou um
"Unable to convert position into screen space" sem abrir o editor.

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

## Ao passar isto a um subagente

O subagente tem teto de 12 passos de ferramenta. Um agente que gaste 1 a `describe_toolset`
e mais 1 a experimentar `get_actors` chega ao fim sem fechar 7 comandos (medido: um dos quatro
estourou o limite). Na `instrucao` dele vao os nomes exatos e os parametros obrigatorios do
`find_actors` - assim ele age ao primeiro passo.

Um agente por ator, cada um com o seu `refPath`, e todos podem correr em paralelo: a fila do MCP
resolve a ordem.
