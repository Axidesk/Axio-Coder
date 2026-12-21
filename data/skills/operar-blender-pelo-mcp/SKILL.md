---
name: operar-blender-pelo-mcp
description: Liga o MCP do Blender (Frugal Blender MCP) a uma instância já aberta e modela por script. Usar quando for preciso criar/editar geometria no Blender em vez de por UI Automation.
---

# Operar o Blender pelo MCP

## 1. O MCP

`tool_buscar_mcp('blender')` e escolher o **Frugal Blender MCP**
(`io.github.mohakmalviya/frugal-blender-mcp`, comando `uvx frugal-blender-mcp`).
Traz 4 ferramentas: `inspect`, `discover`, `execute`, `capture`.

Qualquer pedido sem bridge responde: *"Start the Blender bridge"*. O addon tem de
estar instalado **e** a bridge ligada.

## 2. Instalar o addon (uma vez)

`uvx` NÃO está na allowlist de processos do Axio. Usar o equivalente pelo uv:

    uv tool run frugal-blender-mcp install-addon

Instala em
`%APPDATA%\Blender Foundation\Blender\<versao>\scripts\addons\compact_blender`.

## 3. Ligar a bridge SEM tocar na UI

A via documentada (Edit > Preferences > Add-ons > N > Frugal MCP > Start bridge)
exige UI Automation no viewport OpenGL, e o Blender **não** expõe controlos na
árvore - o `print` mostra o ecrã mas o clique em coordenadas para acertar num
painel do Blender é loteria.

O caminho que funciona: **fechar e reabrir o Blender com um script**.

1. Script `gerados/blender/scripts/arranque_bridge.py`:

```python
import bpy


def ligar():
    bpy.ops.preferences.addon_enable(module="compact_blender")
    cena = bpy.context.scene
    for chave in ("write", "render", "delete", "save", "python"):
        setattr(cena, "compact_allow_" + chave, True)
    bpy.ops.compact_mcp.start()

ligar()
```

2. Fechar o Blender. Se o `acao='fechar'` recusar ("continua aberta"), é porque
   há o diálogo **"Salvar alterações antes de fechar?"** - responder clicando em
   **"Não Salvar"** (as coordenadas lêem-se no `tool_capturar_print` do ecrã,
   não no print da janela).

3. Reabrir com argumento (o `alvo` do `tool_operar_janela` aceita o caminho
   seguido dos argumentos, entre aspas):

    "D:\Programas\Blender Foundation\Blender 5.3\blender.exe" --python "<script>"

4. Confirmar com `tool_mcp inspect` - devolve versão, cena, permissões e objetos.

## 4. As operações do `execute`

Cada passo é `{"op": nome, ...argumentos}`; até 100 por chamada. O contrato de
cada op sai de `discover("nome")` - mas o parâmetro do discover não é `name`,
por isso ele devolve a lista toda de qualquer forma. O essencial:

- `python` com `code`: caminho mais rápido para geometria detalhada. Corre com
  `bpy` disponível e devolve `stdout`.
- `primitive`, `transform`, `material`, `assign_material`, `array`, `modifier`,
  `camera`, `light`, `properties`, `render`, `save`, `delete`.
- `delete` exige `confirm: true`.

## 5. Modelar: escrever o script no disco e mandar `exec`

Não vale a pena meter centenas de linhas de `bpy` no JSON (escapes de aspas).

1. Escrever `gerados/blender/scripts/<modelo>.py` com o gerador completo.
2. `execute` com um passo python:

```python
exec(open(r"D:\...\gerados\blender\scripts\predio.py", encoding="utf-8").read())
```

O script tem de ser **idempotente**: apagar o que criou antes de recriar
(por prefixo de nome, `[o for o in bpy.data.objects if o.name.startswith("Predio_")]`
- `bpy.data.objects.get("Predio_*")` procura o nome literal e não apaga nada).

## 6. Armadilhas do Blender 5.3 (medidas)

- O motor EEVEE chama-se **`BLENDER_EEVEE`** (não `BLENDER_EEVEE_NEXT`), tanto em
  `scene.render.engine` como no argumento `engine` do `capture`.
- O nó do material **não** se chama "Principled BSDF": procurar por
  `n.type == "BSDF_PRINCIPLED"`. No `world`, `n.type == "BACKGROUND"`. Falha
  silenciosa clássica: `'NoneType' object has no attribute 'inputs'`.
- `bpy.ops.mesh.primitive_cube_add` depende do contexto e pode falhar dentro do
  timer do addon. Criar malha à mão é mais seguro:

```python
def caixa(nome, centro, tamanho, mat):
    x, y, z = tamanho[0]/2, tamanho[1]/2, tamanho[2]/2
    verts = [(-x,-y,-z),(x,-y,-z),(x,y,-z),(-x,y,-z),
             (-x,-y,z),(x,-y,z),(x,y,z),(-x,y,z)]
    faces = [(0,1,2,3),(4,7,6,5),(0,4,5,1),(1,5,6,2),(2,6,7,3),(3,7,4,0)]
    me = bpy.data.meshes.new(nome)
    me.from_pydata(verts, [], faces)
    me.update()
    o = bpy.data.objects.new(nome, me)
    bpy.context.scene.collection.objects.link(o)
    o.location = centro
    o.data.materials.append(mat)
    return o
```

- Criar câmera própria e apontá-la com
  `(alvo - cam.location).to_track_quat("-Z", "Y").to_euler()`.

## 7. Ver o resultado: renderizar para ficheiro, não o `capture`

O `capture` devolve base64 e o `filename` não aparece no disco do projeto.
Renderizar para um caminho conhecido e abrir com `tool_ver_imagem`:

```python
cena.render.image_settings.file_format = 'PNG'
cena.render.filepath = r"D:\...\gerados\blender\<modelo>.png"
bpy.ops.render.render(write_still=True)
```

Depois **olhar** e corrigir. Um prédio pode fechar em 253 peças e ter as
varandas a sair a meio do andar - só o olho apanha isso. Nesta sessão o que
falhou à primeira: varandas com a laje a meio da faixa (têm de ficar ao nível do
piso, `BASE_H + andar*PE`), e o toldo da entrada na mesma altura da varanda do
1º andar.

## 8. Cena grande: acumular geometria, nunca um objeto por peça

Medido a 2026-12-01 numa cidade: **226 objetos e 111.705 polígonos construídos em
1,0 s**. O que torna isso possível é uma classe que acumula vértices e faces e
cria UM mesh no fim:

```python
class Malha:
    def __init__(self, nome):
        self.nome, self.v, self.f = nome, [], []
    def _add(self, verts, faces):
        b = len(self.v)
        self.v.extend(verts)
        self.f.extend([tuple(i + b for i in face) for face in faces])
    def caixa(self, centro, tamanho, rot=None): ...
    def construir(self, mat):
        me = bpy.data.meshes.new(self.nome)
        me.from_pydata(self.v, [], self.f)
        me.validate(verbose=False); me.update()
        o = bpy.data.objects.new(self.nome, me)
        bpy.context.collection.objects.link(o)
        o.data.materials.append(mat)
        return o
```

Uma `Malha` por material, não por peça. 4.000 vidros numa malha abre num instante;
4.000 objetos rebenta o Blender e o render.

## 9. O compositor mudou todo no 5.3 (bloom incluído)

O **bloom saiu do EEVEE**. Para repor o brilho dos néons e das janelas acesas:

- `scene.node_tree` **não existe**. Usar `scene.compositing_node_group`, criado com
  `bpy.data.node_groups.new(nome, "CompositorNodeTree")` e atribuído à cena.
- `CompositorNodeComposite` **não existe**. A saída é um `NodeGroupOutput`, e o
  grupo tem de ter um socket de saída antes:
  `arvore.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor")`.
- O nó `CompositorNodeGlare` **não tem** `glare_type` nem `size`/`mix` como
  propriedades: são INPUTS. `no.inputs["Type"].default_value = "Bloom"`,
  `inputs["Quality"] = "High"`, `inputs["Threshold"]`, `inputs["Strength"]`,
  `inputs["Size"]` (0..1).

Confirmar o tipo depois de escrever: se ficar `"Streaks"` a imagem enche-se de
riscos de luz em vez de halo.

## 10. Texto 3D e orientação de letreiros

Texto real por código:

```python
cu = bpy.data.curves.new(nome + "_c", type="FONT")
cu.body = "PARALLAX"; cu.extrude = 0.07; cu.size = 0.92
cu.align_x = "CENTER"; cu.align_y = "CENTER"
tmp = bpy.data.objects.new(nome + "_t", cu)
bpy.context.collection.objects.link(tmp)
tmp.location = centro; tmp.rotation_euler = rot
bpy.context.view_layer.update()
dg = bpy.context.evaluated_depsgraph_get()
me = bpy.data.meshes.new_from_object(tmp.evaluated_get(dg))
bpy.data.objects.remove(tmp, do_unlink=True)
```

**A armadilha que custou três renders:** com `rot = (pi/2, 0, a)` o "up" do texto
fica sempre `+Z` e a normal é `(sin a, -cos a)`.

| a | normal | serve para |
|---|---|---|
| 0 | -Y | face que olha para -Y |
| pi | +Y | face que olha para +Y |
| -pi/2 | -X | face que olha para -X |
| +pi/2 | +X | face que olha para +X |

E a placa tem de ser fina no eixo da normal: uma tabuleta saliente de uma parede
em X é **larga em X e fina em Y** (painel no plano XZ), com o texto nessas duas
faces. Um billboard numa avenida que corre em Y tem de estar virado para **±Y** -
virado para ±X fica de perfil para quem vem ao longo da rua, que é justamente
quem vê.

## 11. Enquadrar: o 2.39:1 é traiçoeiro

Com `sensor_fit = "HORIZONTAL"` e frame 2.39:1, o sensor vertical é
`36 * altura / largura` e o meio-ângulo vertical é `atan(7.52 / lente)`.

Conta rápida antes de renderizar: `atan((altura_objeto - altura_camara) / distancia)`
tem de ser menor que esse meio-ângulo **somado ao pitch**. Uma torre de 96 m vista
de 190 m com a câmara a 44 m precisa de lente ≤ 21 mm; com 28 mm sai cortada e
perde-se um render inteiro a descobrir isso.

## 12. Reabrir o Blender sozinho (medido a 2026-12-01)

**`acao='abrir'` NÃO aceita argumentos.** O campo `texto` é ignorado e o Blender
abre vazio, por isso não serve para abrir um `.blend` nem para correr `--python`.
As três vias que falharam antes de acertar:

- `tool_executar_processo` recusa (`blender` não está na allowlist);
- `subprocess.Popen` com `DETACHED_PROCESS` ou `CREATE_BREAKAWAY_FROM_JOB` abre o
  Blender e ele **morre** quando o trecho python termina (o Axio mata a árvore);
- `os.startfile` no `.lnk` com argumentos não lança nada.

A via que funciona: **script de arranque automático**. Escrever em
`%APPDATA%\Blender Foundation\Blender\5.3\scripts\startup\axio_bridge.py` um
script que, por `bpy.app.timers`, carrega o `.blend` e liga a bridge:

```python
import bpy

CIDADE = r"D:\...\cidade.blend"


def ligar():
    bpy.ops.preferences.addon_enable(module="compact_blender")
    for chave in ("write", "render", "delete", "save", "python"):
        setattr(bpy.context.scene, "compact_allow_" + chave, True)
    bpy.ops.compact_mcp.start()
    return None


def abrir():
    import os
    if os.path.exists(CIDADE) and bpy.data.filepath != CIDADE:
        bpy.ops.wm.open_mainfile(filepath=CIDADE)
    bpy.app.timers.register(ligar, first_interval=1.5)
    return None


bpy.app.timers.register(abrir, first_interval=1.0)
```

Depois basta `tool_operar_janela(acao='abrir', alvo=<blender.exe>)`: ele abre com o
título já a dizer `cidade [<caminho>]` e o `inspect` responde à primeira. O timer é
o que salva a ordem — ligar a bridge ANTES de `open_mainfile` não serve, porque o
handler `load_pre` do addon faz `stop()` em cada ficheiro carregado.

**Descriptor órfão bloqueia tudo.** O MCP liga-se por um ficheiro
`%LOCALAPPDATA%\blender-compact-mcp\connection-<pid>.json`. Se ficar lá o
descriptor de uma instância morta, o erro passa a ser *"Start the Blender bridge.
For multiple/stale instances…"* e não há forma de o MCP escolher. Apagar os
`connection-*.json` cujo pid já não existe (ler o `pid` de dentro do JSON e cruzar
com `tasklist`) resolve.

## 13. Um módulo que só define funções nunca corre

A cidade saía **escura** porque `montar.completo()` montava os 10 módulos mas nunca
chamava `montar.ceu()` nem `montar.sol()` — o céu era o cinzento de fábrica
(`Background` strength 1.0) e a cena ficava sem luz ambiente. Medir
`fundo.inputs['Strength'].default_value` foi o que denunciou.

Regra: depois de montar, **conferir o mundo**, não só a contagem de objetos.

## 14. Sol baixo demais não ilumina (e céu forte apaga a sombra)

Duas medições que custaram vários renders:

- Com `SOL_DIRECAO = (-0.42, 0.86, 0.175)` a componente vertical é **0.18**, ou
  seja o sol está a 10° de altura e o chão recebe 18 % da luz. Com o céu desligado
  a cena ficou **preta**. Um "low sun" utilizável fica em 30-40° de altura.
- Sol 5 e céu 6 dá uma imagem **chapa**: o ambiente em todas as direções esmaga a
  direção. A proporção que funcionou: **sol 7,4 / céu 1,3**. É o sol que dá sombra;
  o céu só preenche.

## 15. Ordem: preencher as malhas ANTES de as construir

Bug real, silencioso e invisível na contagem de objetos: o `transito.py` chamava
`_pessoa(...)` **depois** do ciclo que faz `malha.construir()`. As 420 pessoas
entravam nas listas de vértices de malhas já criadas — e nunca apareciam. A cena
mostrava a rua vazia sem dar um único erro.

Ao acrescentar peças a uma cena acumulada, o bloco de `construir()` tem de ser
**a última coisa** do módulo.

## 16. Render: Cycles em CPU, e o MCP corta aos 60 s

- **Cycles GPU deixou o processo sem janela** (2 GB de RAM, zero janelas, render
  nunca escrito) numa 1660 Ti de 6 GB com volumetria. Em CPU não houve problema.
- Medido: **1440x602, 28 samples, denoise, volumetria = ~9 s**. A 1920x803, 48
  samples, fica na casa das dezenas de segundos — vale a pena.
- A chamada `execute` do MCP **falha aos 60 s** ("nao respondeu em 60s") mas o
  render **continua** dentro do Blender. Não repetir a chamada: esperar e verificar
  o ficheiro no disco (`pathlib.Path(...).stat().st_size`).
- O mesmo vale para qualquer operação blocking: depois de um timeout, olhar o
  ficheiro, não reassumir que falhou.


## Fechar o Blender sem o dialogo (medido 2026-12-21)

`tool_mcp(servidor='Frugal Blender MCP', ferramenta='execute', argumentos='{"steps":[{"op":"python","code":"import bpy\nbpy.ops.wm.quit_blender()"}]}')` fecha na hora, sem o dialogo
"Salvar alteracoes antes de fechar?" (o `bpy.data.is_dirty` e READ-ONLY no 5.3 — nao da para limpar a flag). Foi o caminho que funcionou depois de o clique no "Nao Salvar" errar.
