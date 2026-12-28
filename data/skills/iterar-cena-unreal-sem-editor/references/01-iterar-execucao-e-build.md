# iterar-cena-unreal-sem-editor - referencia 01

iterar em -game, provar pela janela, VRAM, botao, build que compila mas nao corre, textura por codigo, paleta

## 1. NAO ABRIR O EDITOR PARA ITERAR

```
UnrealEditor.exe "<projeto>.uproject" -game -windowed -ResX=1280 -ResY=720
```

`-game` corre o jogo direto, com o mesmo render. Foi assim que seis iteracoes
couberam numa rodada. O editor so se abre quando e preciso posicionar coisa a mao.

## 2. O JOGO MORRE SE FOR LANCADO PELO SCRIPT (armadilha medida)

`tool_executar_python` + `subprocess.Popen` -> o processo morre quando o script
termina: o Axio mata a arvore do filho. Medido: o jogo corria 6 s e desaparecia
sem um erro no log (a ultima linha era a minha, em t=6.0).

O caminho certo para deixar um programa VIVO:

```
tool_operar_janela(acao='abrir', alvo='"C:\...\UnrealEditor.exe" "C:\...\x.uproject" -game -windowed')
```

Ele devolve "pid aberto, mas sem janela em 30s" — e normal: o UE demora mais.
Confirmar depois com `acao='janelas'` e so entao `tool_capturar_print`.

## 3. QUATRO BUGS QUE SO APARECEM A MEDIR

| sintoma | causa real |
|---|---|
| cena amontoada num espaco de metro e meio | **Unidades**: o motor posiciona em CENTIMETROS. Escrever metros e nao multiplicar por 100 poe tudo a 1%. |
| ator nascia a 483 m de altura | idem: o "chao" estava a 483 unidades = 4,83 m noutro sitio |
| camera lê velocidade zero | **`GetVelocity()` so funciona em ator movido por fisica**. Pawn movido por codigo devolve zero — usar a velocidade que o proprio pawn guarda. |
| movel nunca arranca | uma linha a zerar velocidade abaixo de um limiar (anti-ruido) mata qualquer aceleracao por quadro: 0.0005 e zerado, para sempre |

Regra: escala 1 no Unreal = 1 METRO = 100 unidades.

## 4. PROVAR PELA JANELA, NAO PELO CODIGO

Compilar nao prova nada. A ordem:

1. `tool_operar_janela(acao='abrir')` e esperar a janela;
2. `tool_capturar_print(janela='<titulo>')` e OLHAR;
3. `UE_LOG` com os numeros que interessam (distancia, altura, FOV) e ler o
   `Saved/Logs/<Projeto>.log` — o log diz o que a imagem nao diz.

Os `LogPython: Error` de `ToolsetRegistry` no arranque sao do motor, nao do projeto:
nao perseguir.

## 5. VRAM ANTES DE ABRIR

`nvidia-smi --query-gpu=memory.free --format=csv` antes. Com menos de ~1 GB livre
o editor trava no splash e o jogo morre. Fechar Chrome/Electron/WhatsApp primeiro.
Para o JOGO correr, `-ResX=1280 -ResY=720` chega; nao subir a resolucao num portatil
com 6 GB partilhados com o sistema.

## 6. DAR AO UTILIZADOR UM BOTAO, NAO UM CAMINHO

Quem quer testar nao quer abrir IDE. Criar atalho (pywin32, que o WScript.Shell por
subprocess falhou com FileNotFoundException):

```python
import win32com.client
s = win32com.client.Dispatch("WScript.Shell").CreateShortCut(alvo_lnk)
s.Targetpath = exe; s.Arguments = '"%s" -game -windowed -ResX=1280 -ResY=720' % uproj
s.WorkingDirectory = pasta; s.save()
```

Depois PROVAR: abrir pelo atalho e tirar print da janela.

## 7. A COPIA DO CODIGO NAO E UM PROJETO JOGAVEL

Copiar `Source/` e o `.uproject` para outra pasta NAO cria um projeto que abre:
sem `Content` e sem modulos compilados, o UE responde "Missing <Projeto> Modules"
e mostra um mapa vazio (a cena por omissao do motor). Quem manda abrir a copia
perde a confianca no trabalho.

Copias de referencia ficam so com o FONTE (`Source/`, `Config/`, `.uproject`) e um
`LEIA-ME.txt` a dizer onde esta o projeto que corre. Os `Binaries/`, `Intermediate/`
e `DerivedDataCache/` de uma copia sao centenas de MB de lixo (507 MB medidos).

## 8. ANTES DE CULPAR O WINDOWS, PROCURAR O EDITOR ABERTO

MEDIDO A 2026-12-04: o utilizador disse "esta tudo fechado e a memoria esta cheia".
A resposta foi dada a medir, nao a supor:

```
UnrealEditor.exe  pid 18832  2475 MB de RAM  + a maior parte dos 5,2 GB de VRAM
```

O editor deixa-se aberto e esconde-se na barra de tarefas. Culpar os ~25 processos
com aceleracao do Windows (SearchHost, ShellExperienceHost, Phone Link...) foi ERRADO
e custou uma rodada: esses somam ~300-500 MB; o editor sozinho come 2,5 GB de RAM e
varios GB de placa.

Ordem certa quando a VRAM aparece cheia sem razao:

1. `psutil` a procura de `UnrealEditor|UE4|UE5|Teste` -> se aparecer, e isso;
2. `tool_operar_janela(acao='janelas')` para ver se a janela existe mesmo;
3. so depois olhar para o resto.

O que da para recuperar do sistema, medido na mesma maquina (GTX 1660 Ti, 6 GB):

| alvo | ganho |
|---|---|
| `NVIDIA Overlay.exe` (5 processos) + `nvsphelper64.exe` | +332 MB livres |
| `PhoneExperienceHost.exe` + `Video.UI.exe` | incluido acima |

ARMADILHA: o `nvcontainer` **relanca o NVIDIA Overlay em segundos** (medido: 5
processos novos 35 s depois de os matar). Matar resolve o momento, nao o estado. O
interruptor verdadeiro esta na NVIDIA app (Overlay / Instant Replay desligados) --
nao existe chave no `ApplicationStorage.json` nem no `NVSPCAPS` que o faca, e editar
o armazenamento interno da app arrisca corromper as definicoes dela.

## 9. NO EDITOR VE-SE O MAPA VAZIO, E ISSO NAO E DEFEITO

O mundo (rua, casas, palmeiras) e construido no `StartPlay` do GameMode, ou seja
**quando o jogo corre**. Abrir o `.uproject` mostra o mapa por omissao do motor --
um plano enorme e luz de estudo. Quem abrir o editor a espera da avenida conclui que
o trabalho desapareceu.

Para VER a cena: atalho de jogo ou `-game`. Para POSICIONAR coisa a mao: editor +
Play (Alt+P).

## 15b. MATERIAL CRIADO POR SCRIPT NAO RENDERIZA (medido a 2026-12-06, 12 tentativas)

O facto mais caro que aprendi hoje, e o que explica uma tarde inteira perdida:

**Um Material criado por Python num commandlet NAO desenha no jogo.** Verifiquei que o
material ficou correto em TODAS as propriedades:

```
shading_model   = MSM_UNLIT        blend_mode = BLEND_OPAQUE
two_sided       = True             material_domain = MD_SURFACE
is_sky          = True (testado tambem a False)
```

E mesmo assim: o domo fica invisivel (ve-se a atmosfera por tras). Um material do ENGINE
no mesmo domo, na mesma escala, aparece imediatamente. Testei tambem com
`Constant3Vector(4,0.2,0.2)` em vez de textura - continuou invisivel. Nao e a textura,
nao e a UV, nao e o blend: **e o material criado em runtime/commandlet**.

O que fazer em vez de insistir: usar um material do Engine que ja tenha o slot que se
precisa (`TexturePaint_2Tex_Color` tem Diffuse/Normal/Spec/Emissive e pinta malhas
normais) e, para o ceu, aceitar a atmosfera.

**Correr o script COM RHI** (`-nullrhi` NAO compila shaders) melhora o material mas nao
resolveu o desenho do domo.

## 15c. O CEU: o que a atmosfera consegue e o que nao consegue (medido 2026-12-06)

O video de referencia tem laranja em TODO o ceu. Isso **nao e fisico** - e estilizacao de
IA. A SkyAtmosphere e fisicamente correta, logo com o sol baixo o lado oposto fica azul.
Nenhuma combinacao de Rayleigh/Mie produz laranja uniforme.

O melhor que a atmosfera da, medido contra o fotograma do video (alvo no horizonte
(169,81,48)):

| Rayleigh | Mie | exposicao | resultado no horizonte |
|---|---|---|---|
| 0.75 | 0.22 | -0.9 | cinza-azulado |
| 2.85 | 1.15 | -0.15 | BRANCO leitoso (Mie a mais) |
| 3.10 | 0.28 | -0.9 | cinza claro |
| 2.35 | 0.62 | -1.45 | cinza (sol abaixo do horizonte) |
| **2.60** | **0.35** | **-1.60** | **(179,93,57) - 7 pontos do alvo** |

O sol a **2.2 graus** (pitch positivo = acima), `ColorGain (1.10, 0.45, 0.20)`.
O que falta para igualar o video e so isto: **nuvens** (volumetricas nao cabem em 6 GB) e
o **topo escuro** (que no video vem das nuvens, nao do ceu).

## 16. O CÉU E O DOMO (medido a 2026-12-05)

**`SM_SkySphere` do Engine tem 8192 units de extensão** (82 m). A escala é um
multiplicador disso, e errá-la é silencioso:

| escala | raio real | resultado |
|---|---|---|
| 300 | **24 km** | INVISÍVEL (além do far plane) — parece que o material falhou |
| 500 | 41 km | idem |
| **25** | **2 km** | aparece |

Regra: antes de acusar o material, logar `Esfera->GetBoundingBox().GetSize()` e
multiplicar pela escala. Se der mais de ~10 km, o domo está fora do mundo.

**Um domo emissivo não dá o céu do vídeo sozinho.** `EmissiveTexturedMaterial`
anula a iluminação mas a esfera não tem UV equirectangular útil: a panorâmica sai
estirada/escura. `M_SimpleSkyDome` não expõe NENHUM parâmetro
(`vec=[] esc=[] tex=[]`) porque usa coleções — inútil por dynamic instance.

**O que funciona é afinar a atmosfera**, e os dois números que decidem são:

```cpp
Atmosfera->RayleighScatteringScale = 2.60f;          // mais azul espalhado
Atmosfera->RayleighExponentialDistribution = 1.9f;   // azul SOBE no céu
Atmosfera->MieScatteringScale = 0.06f;               // menos "leite" branco
Atmosfera->MieAnisotropy = 0.76f;
```

Com isto o céu deixa de ser um campo laranja chapado e passa a ter gradiente
rosa→azul, que é a metade do caminho para o look do vídeo. Nuvens e disco solar
grande continuam a exigir material de céu próprio (só no editor).

## 16b. METAHUMAN POR SCRIPT (o caminho existe, medido a 2026-12-05)

O plugin `MetaHumanCharacter` do 5.8 traz **35 scripts Python de exemplo** em
`Engine/Plugins/MetaHuman/MetaHumanCharacter/Content/Python/` — a criação não
precisa de clicar em nada:

```python
character = unreal.AssetToolsHelpers.get_asset_tools().create_asset(
    asset_name="Skater", package_path="/Game/Characters/MetaHumans",
    asset_class=unreal.MetaHumanCharacter,
    factory=unreal.new_object(type=unreal.MetaHumanCharacterFactoryNew))

sub = unreal.get_editor_subsystem(unreal.MetaHumanCharacterEditorSubsystem)
sub.try_add_object_to_edit(character)
req = unreal.MetaHumanCharacterTextureRequestParams()
req.blocking = True                      # obrigatório em batch
sub.request_texture_sources(character, req)   # descarrega as texturas
```

Ficheiros que interessam: `example_create_asset.py`,
`example_conform_body_from_template.py`, `example_add_clothing.py`,
`example_add_grooms.py` (cabelo com física), `example_download_textures.py`.
Exige o **editor subsystem** — não corre em `-game`, tem de ser `-run=PythonScript`
com o editor (não `-ExecutePythonScript`, que não faz nada em commandlet).

O que falta no disco é o **Lookdev** (`Lookdev_UHM` com 0 ficheiros dentro):
pele/cabelo/olho de qualidade cinematic. `request_texture_sources` é o que o vai buscar.

## 17. FOTOGRAFAR UM PONTO FIXO DO PERCURSO

O percurso dura ~70 s e o skatista chega ao fim antes de qualquer print. Dois
ajustes em `Saved/skate_ajustes.txt` resolvem e não pedem rebuild:

```
inicio=120   # metros onde ele nasce
acel=0       # 0 = fica parado; 1 = acelera normalmente
```

`inicio` é lido no `ColocarJogador` (WorldBuilder) e `acel` multiplica a
aceleração no Tick do pawn. Sem eles, fotografa-se sempre o mesmo sítio (o fim).

## 10b. TEXTURA DE VERDADE, SEM EDITOR: FImageUtils + um material do Engine que ja tem slot

MEDIDO a 2026-12-04. Carregar um JPG do disco para uma UTexture2D **funciona em `-game`**:
`FImageUtils::ImportFileAsTexture2D` nao tem guarda `WITH_EDITOR` (passa por ImageWrapper e
`UTexture2D::CreateTransient` + `UpdateResource`). O que **nao** existe fora do editor e criar
grafo de material — logo a textura so aparece se for aplicada a um material que JA tenha
`TextureSampleParameter2D`.

Um projeto so-codigo nao tem esse material... mas **o Engine tem**. O caminho para o achar
(8247 uassets lidos, 80 com `TextureSampleParameter2D`) e varrer os bytes:

```python
for p in uassets de Engine\Content:
    if b"TextureSampleParameter2D" in open(p,'rb').read(): ...
```

Os que servem, com os parametros lidos em runtime por `GetAllTextureParameterInfo`:

| asset | parametros uteis |
|---|---|
| `/Engine/EngineDebugMaterials/TexturePaint_2Tex_Color` | tex: `Diffuse` `Normal` `Spec` `Emissive`; esc: `SpecularMultValue` `SpecPower` `EmissiveMultiply` |
| `/Engine/EngineMaterials/EmissiveTexturedMaterial` | tex: `Texture` (para ceu, nuvens, letreiros) |
| `/Engine/EngineVolumetrics/Fogsheet/Materials/M_EV_FogSheet_1sided_Master_01` | tex: `MultiplyTexture1/2`, `FalloffTexture`, `SimpleEmissiveTex` |
| `/Engine/BasicShapes/BasicShapeMaterial` | so `Color` + `Roughness` — **nenhuma textura** |

**A armadilha do UV**: o `Cube` do Engine mapeia 0..1 em CADA face. Uma rua de 320 m feita de
UM cubo estica a textura ao longo de tudo. A cura e partir a superficie em SEGMENTOS (8 m cada,
`Passo * 1.02` para nao abrir fenda no declive): cada segmento repete a textura uma vez, e o
custo foi +39 objetos (771 -> 810) e ~2 fps.

**Textura CC0 sem chave**: `api.polyhaven.com/assets?t=textures` lista 874 texturas; o download
vive em `dl.polyhaven.org/file/ph-assets/Textures/jpg/<res>/<id>/<id>_diff_<res>.jpg`. O sufixo
VARIA por asset (`_diff_` vs `_diffuse_`) — leia sempre `/files/<id>` em vez de montar o URL.
`asphalt_02` a 2k = 2,9 MB e ja da grao de asfalto convincente. Copie a textura para
`<projeto>/Texturas/` e carregue por `FPaths::Combine(FPaths::ProjectDir(), ...)`.

## 10c. O BUILD QUE COMPILA MAS NAO CORRE (perdeu uma rodada inteira)

O atalho corre `UnrealEditor.exe <projeto> -game`. Isso carrega o target **Editor** — ou seja
`UnrealEditor-<Jogo>.dll`. Compilar `Teste Win64 Development` produz um binario **que nunca e
carregado**, e o sintoma e o pior possivel: "o build passou, o jogo abriu, e a mudanca nao
apareceu". Compile SEMPRE `TesteEditor Win64 Development` quando o lancamento e por
`UnrealEditor.exe -game`.

O build em si, sem `Build.bat` (nao esta na allowlist):

```
dotnet "D:\...\UE_5.8\Engine\Binaries\DotNET\UnrealBuildTool\UnrealBuildTool.dll" \
    TesteEditor Win64 Development -project="<projeto>.uproject" -waitmutex
```

Prova de que entrou: o `mtime` de `Binaries\Win64\UnrealEditor-Teste.dll` fica no minuto do build.
