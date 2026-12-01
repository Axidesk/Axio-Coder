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

1. Script `gerados/blender/arranque_bridge.py`:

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

1. Escrever `gerados/blender/<modelo>.py` com o gerador completo.
2. `execute` com um passo python:

```python
exec(open(r"D:\...\gerados\blender\predio.py", encoding="utf-8").read())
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
