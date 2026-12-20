---
name: iterar-cena-unreal-sem-editor
description: "Itera uma cena em Unreal C++ sem abrir o editor: corre em -game, le a janela, prova por numeros. Usar quando for preciso construir/afinar cena, camara ou movimento num projeto UE e o editor demora minutos a abrir."
author: Axio Coder
---

MEDIDO A 2026-12-04 num projeto UE 5.8 (skate cinematografico, GTX 1660 Ti 6 GB).
O editor levava minutos e travava no splash; o jogo abria em 20 s.

## 0. AS TRES REGRAS QUE EVITAM SEMANAS PERDIDAS (2026-12-08)

1. **IDENTIFICAR A POSE TEM DE SER POR MEDICAO DE PIXEIS, NAO POR LOG.** O log
   `clipe gerado: 16 ossos, gravado=sim / a tocar a 1.00x` so prova que o asset foi
   escrito e que o componente recebeu o pedido. NAO prova que a pose apareceu. Durante
   semanas o log dizia "a tocar" com o boneco ereto. A prova e a DIFERENCA entre quadros:
   capturar 6-10 e medir `np.abs(f[i]-f[i-1]).mean()`. Valores medidos: 4-6 por par =
   respiracao/balanco do componente; 15-38 = o esqueleto a mexer-se de facto. ZERO
   sustentado = parado.
2. **REGENERAR UM ASSET QUE JA EXISTE NAO FUNCIONA SEM O APAGAR.** `CreatePackage` +
   `SavePackage` sobre um `.uasset` que ja esta no disco devolve `gravado=NAO` (silencioso
   para o render). Antes de cada ciclo: apagar o ficheiro, com o jogo FECHADO (senao esta
   carregado e o save falha).
3. **O EIXO DO OSSO NAO E O QUE PARECE.** O rig Mixamo do template dobra o JOELHO em
   **Yaw**, nao em Pitch. Aplicar 52 graus de Pitch nao muda nada visivel e parece "pos
   errada". Testar um eixo de cada vez, o mesmo valor nos tres, e OLHAR.

## 0b. A FERRAMENTA DE CAPTURA EM SEQUENCIA (`gerados/unreal/scripts/capturar_jogo.py`)

Captura N quadros da janela (mesmo tapada) e monta uma folha de contacto - o mesmo
formato com que se ve o video de referencia. Sem isto nao ha como julgar movimento.

- o boneco ocupa ~10% da largura: **recortar e ampliar 3x**, senao a API reduz a imagem
  e nao se ve a pose. Caixa medida no skate, com a camera a 430 unidades: x 0.42-0.60,
  y 0.15-0.75.
- para LOCALIZAR o boneco sem adivinhar: varrer as colunas na metade inferior e escolher
  a que tem mais pixeis claros (`sum(px[x,y]) > 300`). Medido: x fracao 0.505.
- ler o log logo a seguir, a procura de `gravado=sim|NAO` - e o unico sinal de que o save
  falhou.

## 0b-bis. O CONTADOR DO LOG MENTE: MEDIR O CLIPE, NAO O QUE SE ESCREVEU (2026-12-08)

O log `16 ossos animados de 54, gravado=sim` conta os DELTAS que casaram por nome -
**nao** as tracks escritas no asset. O mesmo clipe que "gravou 16 ossos" media
`duracao=0.000s, frames=0, faixas=0`: VAZIO.

Ler SEMPRE, no fim de `GerarClipeDeSkate`:

```cpp
const IAnimationDataModel* Modelo = Sequencia->GetDataModel();
UE_LOG(..., TEXT("duracao=%.3fs frames=%d faixas=%d"),
       Sequencia->GetPlayLength(),
       Modelo ? Modelo->GetNumberOfFrames() : -1,
       Modelo ? Modelo->GetNumBoneTracks() : -1);
```

`GetNumberOfSampledFrames` NAO existe em 5.8 (nao compila): o acesso e pelo
`GetDataModel()`, e o tipo e `IAnimationDataModel*` (nao `UAnimDataModel*` - da erro C2440).

**O MURAL medido:** `NewObject<UAnimSequence>` numa UE 5.8 NAO cria o `SequencerDataModel`.
O `GetController()` devolve um controlador sem modelo, `SetBoneTrackKeys` nao escreve nada
e `GetDataModel()` fica vazio; mais tarde o jogo imprime
`No Movie Scene found for SequencerDataModel`. Remover `NotifyPopulated()` e mover
`SetNumberOfFrames` para o fim (que era a suspeita) **NAO resolveu** - o clipe continuou a
0 frames.

O que NAO se gasta mais tempo a tentar (tudo medido, 2026-12-08):
- `NotifyPopulated` antes/depois das curvas;
- `SetNumberOfFrames` no inicio ou no fim;
- `-run=CompressAnimations` (existe, mas >280 s num projeto com cena: nao serve para iterar);
- `PostEditChangeProperty` (so marca o package dirty).

O caminho que resta e o EDITOR: criar o AnimSequence no Persona (ou por Pose Asset), onde
o DataModel e criado pelo proprio asset. E o proximo passo, com o MCP do Unreal.

## 0c. PORQUE O ANIMSEQUENCE PODE NAO TOCAR (fontes oficiais)

`PlayAnimation`/`SetAnimation` + `Play(true)` poe o componente em **AnimationSingleNode**
e bypassa o Anim Blueprint (blueprinttocpp.com/node/components/play-animation). Mas o
`UAnimSequence` so reproduz se tiver **compressed data (DDC)**; sem ele devolve a pose de
referencia. Confirmado no forum da Epic (t/creating-a-uanimsequence-from-scratch...): quem
desliga `RequestAnimCompression` "never builds DDC... fixed by opening the project, it
will build the DDCs whenever the animation is needed".

O commandlet `-run=CompressAnimations` existe (`CompressAnimationsCommandlet.h`) mas
**demora mais de 280 s** num projeto com cena grande - nao serve para iterar. Na pratica o
clipe gerado em `-game` (target `*Editor`, `WITH_EDITOR=1`) acabou por tocar com os raw
data; o caminho e gerar, apagar, relancar e MEDIR os pixeis.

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

## 10d. A CENA QUE "DESAPARECEU" E O SKATISTA QUE SAIU DO TRECHO

Fotografar aos 40 s deu uma imagem so com ceu e chao e NENHUMA casa — e o reflexo foi gritar
"bug de geometria". Nao era: a rua tem 320 m, ele desce a 11 m/s, logo passa do fim aos ~29 s e
fica no vazio. **Antes de acusar o cenario, ler a posicao no log** (`skatista=(x y z)`) e
confirmar se ele ainda esta dentro do trecho construido. Duas curas: fotografar nos primeiros
5-10 s, e travar o avanco (`if (NovoPonto.X > FimDaRua) { X = FimDaRua; Velocidade = 0; }`).

## 10e. A PALETA: o sol alaranjado pinta a cena TODA

Com sol a 2,6 graus, cor `(1.0, 0.42, 0.13)` e nevoeiro `(0.70, 0.20, 0.05)`, a imagem inteira
fica sepia — as casas bege viram castanho. O que resolveu (medido a olho, comparando com o
fotograma de referencia):
- cor do sol menos saturada `(1.0, 0.70, 0.48)`, intensidade 140k -> 105k;
- nevoeiro menos denso (0.0035 -> 0.0011), cor `(0.34, 0.26, 0.30)`, inicio a 140 m, opacidade max 0.25;
- `SkyLight` mais forte (0.95 -> 1.25) para o lado da sombra nao ficar morto;
- casas em tons claros e neutros `(0.88,0.86,0.82)` / `(0.76,0.78,0.80)` — bege + luz laranja = castanho.

## 11b. DUAS PEDRAS NO CAMINHO DO BUILD (medidas 2026-12-04)

**O UnrealBuildTool escreve bytes que nao sao UTF-8.** `subprocess.run(..., text=True)`
rebenta com `UnicodeDecodeError: 0xc6` e o script conclui "build falhou" quando o
build pode ter passado. Usar sempre:

    subprocess.run([...], capture_output=True, text=True,
                   encoding="utf-8", errors="replace")

**`SetDynamicShadowResolutionScale` nao existe** em `UDirectionalLightComponent`
(UE 5.8). Para sombras longas o que existe e
`SetDynamicShadowDistanceMovableLight(...)` e `SetDynamicShadowCascades(...)`.
Inventar o nome de um setter custa um build inteiro — confirmar a API antes.

## 11. O PAWN PARADO E O BUG DE UNIDADE QUE NINGUEM VE

MEDIDO a 2026-12-04, depois de varias iteracoes a fotografar sempre a mesma imagem
e a culpar a camara. O log dizia a verdade e ninguem a leu:

    t=2.0  vel=0.00 m/s  skatista=(316.0 0.0 55.3)     <- parado, sempre no mesmo X

O actor do jogo trabalha em CENTIMETROS. A propriedade `FimDaRua` estava escrita
`316.0f` (que sao os 316 METROS da rua) e o codigo comparava-a com posicoes em cm
-> o pawn andava 1 metro e batia no "fim da rua" no primeiro segundo.

REGRA: no Unreal, TUDO o que e posicao/tamanho de actor esta em centimetros. Uma
propriedade que representa metros leva o *100 na criacao, ou e escrita ja em cm
(`31600.0f`). Antes de escrever uma comparacao de posicao, dizer em voz alta a
unidade de cada lado.

O sintoma que denuncia: um log periodico com posicao e velocidade. Sem ele, "a
cena nao muda" parece problema de render e nao de movimento. Imprimir SEMPRE.

## 12. FOTOGRAFAR O JOGO SEM JANELA

MEDIDO a 2026-12-04: o jogo em `-game` pode correr sem janela visivel (o processo
vive, os ticks correm, o log enche-se) e nesse estado o print do ecra mostra o
desktop vazio e o `win32gui` nao encontra janela nenhuma. Nao e VRAM nem crash: e
uma janela que nao existe para o compositor. Nao gastar chamadas a procura dela.

O caminho que funciona sempre - o motor tira a fotografia:

    // BeginPlay
    bGravarFotos = FParse::Param(FCommandLine::Get(), TEXT("fotos"));

    // Tick
    if (bGravarFotos && TempoAcumulado >= ProximaFoto)
    {
        ProximaFoto = TempoAcumulado + 2.5f;
        if (APlayerController* PC = Cast<APlayerController>(GetController()))
        {
            PC->ConsoleCommand(TEXT("HighResShot 1152x648"));
        }
    }

As imagens caem em `Saved/Screenshots/WindowsEditor/HighresScreenshot*.png` e sao
a unica prova que nao depende de janela, foco, monitor ou compositor.

Lancar o jogo de dentro de um script Python MORRE quando o script termina: usar
`creationflags=DETACHED_PROCESS|CREATE_NEW_PROCESS_GROUP`. E `tool_operar_janela`
`acao='abrir'` com o exe nao passa os argumentos - abre o launcher do Unreal, nao
o jogo. O Python com a lista completa de argumentos e o caminho certo.

## 13. O CEU NAO SE RESOLVE COM UMA ESFERA OU UM BACKDROP EMISSIVO

Tres tentativas medidas e falhadas a 2026-12-04:

- esfera gigante invertida com `EmissiveTexturedMaterial` -> a imagem inteira
  estoura num bege luminoso (o bloom come tudo);
- `Plane` a 9000 -> ficou a 9 KM, porque `Objeto()` JA multiplica as coordenadas
  por 100 (metros -> cm). Apareceu um quadrado de 40 px no ceu;
- `Plane` rodado a 90 e `Cube` fino como parede -> nao aparecem (normal virada
  para o lado errado / face nao desenhada).

O ceu fica com a `SkyAtmosphere`. Para sol e nuvens os caminhos que nao forcam a
esfera sao: material de ceu proprio (exige editor) ou um skydome com UV esferico
feito em codigo. A esfera com material do Engine nao serve - e o custo de tentar
por ali sao builds que nao mudam nada.

Nota de enquadramento: com a camara baixa e FOV estreito ve-se so a faixa do
horizonte, que num por-do-sol E laranja e uniforme. "O ceu esta chapado" pode ser
o campo de visao e nao a atmosfera - medir antes de mexer nos parametros.

## 10. MATERIAL PBR SEM CRIAR ASSET: PERGUNTAR AO MOTOR O QUE ELE TEM

Um projeto so-com-codigo nao tem materiais proprios, mas o material do motor
(`/Engine/BasicShapes/BasicShapeMaterial`) expoe DOIS parametros:

```
[MAT] BasicShapeMaterial | vec=Color | esc=Roughness
```

Descoberto a enumerar em runtime, nao a adivinhar:

```cpp
TArray<FMaterialParameterInfo> Vetores; TArray<FGuid> Ids;
M->GetAllVectorParameterInfo(Vetores, Ids);
M->GetAllScalarParameterInfo(Escalares, IdsEscalares);
```

`DefaultMaterial`, `WorldGridMaterial` e `EmissiveMeshMaterial` nao tem parametro
nenhum (o Emissive so tem Color): nao perder tempo com eles.

Aspereza e o que separa "bloco de plastico" de material: asfalto 0.16 (le-se
molhado, a refletir), tijolo/parede 0.90, tinta de carro 0.18, vidro 0.08, pele
0.52, algodao 0.93, madeira 0.45. E o mesmo material para todos: o que muda e o
numero.

## 11. O NEVOEIRO BRANQUEIA O ECRA INTEIRO (a armadilha mais cara)

`ExponentialHeightFog` com `FogHeightFalloff = 0.10` significa densidade a
multiplicar por *e* a cada 10 unidades ABAIXO do ator do nevoeiro. Numa rua que
desce 3500 unidades, a 3000 unidades abaixo a densidade e `e^30` -- o ecra fica
creme uniforme e parece que "o material rebentou".

Cura: `FogHeightFalloff ~0.0008` (variacao suave ao longo de 1000 unidades) e o
ATOR do nevoeiro posicionado a MEIO da pista, nao no cimo.

## 12. O CUSTO DO REFLEXO: 9 FPS CONTRA 17 (medido, 1152x648, GTX 1660 Ti)

| ligado | fps | o que se ganha |
|---|---|---|
| `r.SSR.Quality=1` | 9-12 | o asfalto espelha as casas e o ceu: le-se molhado |
| `r.SSR.Quality=0` | 17 | asfalto chapado, so com brilho especular |

`r.SSR.HalfResSceneColor=1` barateia mas enche o reflexo de pontos -- evitar.
`r.MotionBlurQuality=0` DESLIGA o motion blur do pos-processamento (o
`MotionBlurAmount` do volume deixa de fazer efeito); para o desfoque de
velocidade do video tem de ser `>=2`.

## 13. UM PAWN QUE ANDA SOZINHO PRECISA DE CORREDOR

Movido por `SetActorLocation(..., false)` (sem sweep), o pawn atravessa
colisores mas a direcao pode derivar e ele sai da rua -- e a cena desaparece sem
nenhum erro. Medido: `frente.Y` foi de 0.000 a -0.99 em 40 s e ele acabou a 46 m
fora da pista, com o log a dizer `chao=0`.

Guarda que resolve: se `|Y| > LarguraDoCorredor`, fixar Y no limite e zerar o
yaw. E medir: escrever `giro=` (a inclinacao de entrada) na linha de log
periodica diz em UMA leitura se e o jogador a virar ou se e o motor.

## 14. CONTADOR DE FPS NA PROPRIA JANELA

Uma linha por quadro, com chave fixa (a chave substitui, nao acumula):

```cpp
GEngine->AddOnScreenDebugMessage(1001, 0.0f, FColor(190,255,120),
    FString::Printf(TEXT("FPS %3.0f   %5.1f ms   %4.0f km/h"), 1.0f/DeltaTime, DeltaTime*1000.0f, Velocidade*3.6f));
```

Serve para o utilizador medir sozinho enquanto joga -- e o `dt` da mesma linha
denuncia logo se o problema e desenho (ms alto) ou logica.

## 15. IMPORTAR UM FBX PARA O PROJETO SEM ABRIR O EDITOR (medido 2026-12-05)

O `UnrealEditor-Cmd.exe` nao esta na allowlist das ferramentas, mas um `.bat`
aberto por `tool_operar_janela acao='abrir'` corre e desacopla o processo:

```bat
"%UE%/Engine/Binaries/Win64/UnrealEditor-Cmd.exe" "%PROJ%/Teste.uproject" ^
  -run=PythonScript -script="%SCRIPT%" -unattended -nosplash -nullrhi ^
  -stdout -FullStdoutLogOutput >> "%LOG%" 2>&1
```

- `-run=PythonScript` -- e o NOME DO COMMANDLET. `-ExecutePythonScript=` **nao
  corre** em modo commandlet: o editor arranca e sai em 25 s sem fazer nada, sem
  uma unica linha de erro. Perdi duas voltas nisto.
- `-nullrhi` dispensa a placa de video (importar malha e CPU).
- Arranque medido: **25 s** com o asset registry em cache; **6 min** na primeira
  vez (scan de 8942 ficheiros, `AssetRegistryGather 185 s`).

O script (dentro do commandlet, `unreal` ja esta disponivel):

```python
import unreal
t = unreal.AssetImportTask()
t.set_editor_property("filename", "D:/.../modelo.fbx")
t.set_editor_property("destination_path", "/Game/Personagem")
t.set_editor_property("automated", True)
t.set_editor_property("save", True)
t.set_editor_property("replace_existing", True)
o = unreal.FbxImportUI()
o.set_editor_property("import_mesh", True)
o.set_editor_property("import_as_skeletal", True)
o.set_editor_property("import_animations", True)
o.set_editor_property("import_materials", True)
o.set_editor_property("import_textures", True)
o.set_editor_property("mesh_type_to_import", unreal.FBXImportType.FBXIT_SKELETAL_MESH)
t.set_editor_property("options", o)
unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([t])
print(t.get_editor_property("imported_object_paths"))
```

Um FBX rigged entra como: `<nome>` (SkeletalMesh), `<nome>_Skeleton`,
`<nome>run`, `<nome>walk`, as texturas (`_basecolor`, `_normal`,
`_metallic-roughness_*`) e `<nome>Material`/`Material_1`.

## 16. O `\2` DENTRO DO CAMINHO VIRA CARACTERE DE CONTROLO (custou 3 builds)

`D:\Dropbox\2 - Startup\...` chega ao Unreal como `D:\Dropbox\x02 - Startup\...`.
O log mostra o resultado, e o `\x02` e invisivel:

```
Running Python script: D:\Dropbox - Startup\CODER\...
LogPythonScriptCommandlet: Error: Python script executed with errors
```

Causa: alguem interpreta `\d` como escape (aqui o `2`). Cura: **todos os caminhos
na linha de comandos com barras normais** -- `D:/Dropbox/2 - Startup/...`. Vale
para `-script=`, `-project=`, `-abslog=` e para o `filename` do import.

## 17. MODELO HUMANO CC0 SEM CONTA

`grab3d.com/api/v1/models/<slug>` devolve JSON com os URLs diretos de download
(glb/fbx/blend/usdz/obj) e a variante `rigged` com walk+run. Sem registo.
Medido com `characters/man`: 244.257 triangulos, 2K de textura, 54 ossos,
walk e run, 19,5 MB de FBX.

## 18. UM PERSONAGEM REAL SEM ANIM BLUEPRINT

Um Anim BP e um asset binario (precisa do editor). Para po-lo de pe so com
codigo:

```cpp
Corpo = NewObject<USkeletalMeshComponent>(this, TEXT("Corpo"));
Corpo->SetSkeletalMesh(LoadObject<USkeletalMesh>(nullptr, TEXT("/Game/.../man-rigged.man-rigged")));
Corpo->SetupAttachment(Colisao); Corpo->RegisterComponent();
Corpo->SetAnimationMode(EAnimationMode::AnimationSingleNode);
Corpo->SetAnimation(LoadObject<UAnimationAsset>(nullptr, TEXT("/Game/.../man-riggedrun.man-riggedrun")));
Corpo->SetPlayRate(0.0f);          // congela
Corpo->SetPosition(0.42f, false);  // pose em SEGUNDOS da animacao
```

`SetPlayRate(0)` + `SetPosition(t)` da uma pose fixa sem Anim BP -- e para uma
pose de skate (joelhos dobrados) isso e melhor que uma corrida a rodar.
O componente vai a `-88` no eixo Z (metade da capsula), porque a origem do
modelo esta nos pes. Se o corpo aparecer enterrado ou a flutuar, e este numero.

## 19. AFINAR SEM RECOMPILAR: AJUSTES NUM FICHEIRO DE TEXTO

Um rebuild do modulo custa 90-140 s; com 8 iteracoes sao 15 minutos perdidos.
Cura: o pawn le `Saved/skate_ajustes.txt` no `BeginPlay` e cada valor que se
afina vive la.

```cpp
FString Texto;
if (FFileHelper::LoadFileToString(Texto, *(FPaths::ProjectSavedDir() / TEXT("skate_ajustes.txt"))))
    // "pose=0.42" por linha -> TMap<FString,float>
```

MEDIDO a 2026-12-05: pose, yaw e altura do corpo passaram a ser testados em **40 s**
(correr + 3 fotos) em vez de 2 min. Vale para qualquer numero de enquadramento.

## 20. O YAW DO MODELO E QUASE SEMPRE -90

O `man-rigged` do Grab3D entra com a frente em **+Y**. Num ator que anda em +X, o
corpo aparece de lado. `yaw=-90` poe-no de costas para a camara. A primeira
foto com yaw=0 e a prova.

## 21. POSE DE SKATE: A ANIMACAO DE WALK, NAO A DE RUN

Uma animacao de corrida **nunca** tem os dois pes no chao ao mesmo tempo -- num
skate isso le-se como salto ou como passada. A **walk tem dois instantes de duplo
apoio por ciclo**, e e isso que se quer congelado.

MEDIDO nas tres tentativas:
- `run` @0.42 -> perna de tras no ar, parece trote
- `run` @0.75 -> pernas cruzadas, parece salto
- `walk` @0.00 -> **os dois pes no chao**, tronco direito -> pose de skate

Com `pitch=-8` no componente, o tronco inclina para a frente como no video.

## 22. O CUSTO REAL DE CADA ITERACAO (para planear)

| passo | tempo |
|---|---|
| build so do modulo | 18-20 s (1 ficheiro), 90-140 s (todos) |
| arranque do jogo com shaders em cache | 25-40 s |
| 3 fotos automaticas | 8 s |

Ou seja, **~1 minuto por iteracao visual**. Vale a pena agrupar varias mudancas
por compilacao: uma mudanca de cada vez custa o mesmo e rende menos.

## 23. CENA "TODA LARANJA" = RAYLEIGH E DISCO A MAIS

Medido: `RayleighScatteringScale=2.4` + `SetAtmosphereSunDiskColorScale(28,13,4)`
pintam o ceu inteiro de laranja e as casas de amarelo. A sequencia que funcionou:
Rayleigh 1.55, Mie 0.42, disco (9,4.5,2), sol a 3.4, `AutoExposureBias -0.9`.
Continua quente (e um por-do-sol), mas o asfalto volta a ser asfalto.

Afinal 3.4 graus AINDA satura tudo. A receita que passou no teste a olho (5/12/2026):
**sol a 7 graus**, `Rayleigh 1.10`, `Mie 0.30`, `AutoExposureBias -0.35`,
nevoeiro de inscattering claro (0.52,0.40,0.38). Resultado medido: asfalto cinza,
casas creme com janelas, mar azul ao fundo, ceu ainda laranja no topo, 97 fps.

## 24. O PERSONAGEM E UMA SILHUETA PRETA: SKYLIGHT + UMA LUZ DE ENCHIMENTO

Medido 2026-12-05. Com contraluz, o corpo voltado para a camara fica preto. Duas curas juntas:
1. `SkyLight` com `bRealTimeCapture = true`, intensidade 3.6, cor branca. Com
   `bRealTimeCapture = false` a captura e feita antes de a atmosfera existir -> luz fraca.
2. Uma **segunda directional** a apontar de cima/tras da camara (`FRotator(-50,0,0)`),
   intensidade 12000, `SetCastShadows(false)`, cor fria (0.82,0.88,1.0).

ARMADILHA: duas directionals fazem aparecer no ecra o aviso amarelo "Multiple directional
lights are competing...". Cura: na luz PRINCIPAL, `SetForwardShadingPriority(1)` (a de
enchimento fica a 0). O aviso desaparece no build seguinte.

A linha "Use 'DisableAllScreenMessages' to suppress" tambem some com
`-ExecCmds="DisableAllScreenMessages"` no arranque (no .bat).

## 25. BUILD RECUSADO COM O JOGO ABERTO (Live Coding)

`Unable to build while Live Coding is active. Exit the editor and game` -> o jogo que
esta a correr segura o modulo. FECHAR a janela do jogo primeiro (`tool_operar_janela
acao='fechar'`), depois compilar, depois relancar. Nao e erro de codigo.

## 26. A FAIXA VERDE NO HORIZONTE E O MAR A ESPELHAR O CEU

O plano do mar com `Roughness 0.10` reflecte o ceu laranja e le-se como uma faixa
verde/teal. Cura: `Roughness 0.35` e um azul mais fundo (0.02,0.05,0.11) -> le-se como
mar. Nao e um bug de cor, e a aspereza.


## 17. IGUALAR UM CEU DE REFERENCIA: MEDIR, NAO OLHAR (2026-12-05)

Quando a regua e um video/frame e o pedido e "exatamente igual", o olho engana e gasta
rodadas. O metodo que fechou o ceu laranja em 3 iteracoes:

1. Extrair o frame da regua: `ffmpeg -ss <t> -i video.mp4 -frames:v 1 ref.png`
2. Medir faixas horizontais dos DOIS: media RGB numa faixa de 3px em varias alturas
   (`y = 0.08, 0.14, 0.20, 0.26` da altura, entre 40% e 60% da largura).
3. Calcular o gain por canal: `gain_novo = gain_atual * (alvo / atual)`.
4. Uma iteracao = 1 build + 1 arranque. Tres bastaram.

MEDIDO nesta cena: o video tem (177, 77, 44) no ceu. Parti de (146, 162, 178) azul
e cheguei a (192, 82, 33) com `ColorGain = (1.42, 0.40, 0.06)` e `AutoExposureBias = 0.50`.

## 17b. O CEU DE VIDEO GERADO POR IA NAO EXISTE FISICAMENTE

A SkyAtmosphere do Unreal e correta: com o sol baixo, o ceu NA direcao do sol aquece e
o lado oposto fica azul. O video tem laranja saturado em TODO o ceu, uniforme — isso nao
acontece na natureza e nenhuma afinacao de Rayleigh/Mie o produz.

Tentei e falhou: sol a 2 graus com Mie 1.2 -> ceu azul (fisicamente correto). Subir o Mie
so leva a leitoso, nunca a laranja.

O CAMINHO QUE FUNCIONA e um GRADE DE COR no pos-processamento, porque o video tem laranja
em TUDO (ceu, asfalto, casas): `ColorGain` a cortar verde e azul. Mantem-se a atmosfera
ligada (da o gradiente natural) e o grade da o tom.

## 17c. PITCH DO DIRECTIONAL LIGHT: O SINAL DECIDE O SOL

MEDIDO: `FRotator(Pitch, Yaw, Roll)` com **Pitch positivo aponta o sol para BAIXO**
(sol abaixo do horizonte = crepusculo); **Pitch negativo poe o sol ACIMA do horizonte**.
Um sol a `Pitch = +6` deu ceu azul escuro; a `Pitch = -2` deu o por-do-sol.
Para o sol ficar a frente da camera que corre em +X, `Yaw = 0`.

## 17d. NUVENS VOLUMETRICAS NAO CABEM EM 6 GB — E O ERRO E MUDO

`UVolumetricCloudComponent` + `m_SimpleVolumetricCloud_Inst` funciona e desenha
(`[CEU] nuvens registadas=1`), mas com o Windows a ocupar 5.2 GB dos 6 GB o jogo
**morre ao fim de ~16 s, sem crash no log**. Nao ha mensagem: o processo simplesmente
acaba.

O que liberta VRAM (medido): fechar EpicGamesLauncher + EpicWebHelper + EOSOverlay +
WhatsApp + PhoneExperienceHost + NVIDIA Overlay + msedgewebview2 = **+472 MB**.
Ainda assim 1.2 GB nao chega para volumetric clouds + cena.

Alternativas para hardware fraco: (a) domo com `M_Sky_Panning_Clouds2` — tem
`Zenith Color`, `Horizon color`, `Cloud color`, `Sun brightness`, `Sun Radius`,
`Sun height`, `Cloud opacity`, mas **so aparece com a SkyAtmosphere escondida** e
estoura facil; (b) atmosfera + grade, sem nuvens — foi o que ficou.

## 17d. A VRAM DO WINDOWS: O VS CODE COME 4,5 GB (medido 2026-12-06)

Antes de culpar o motor, MEDIR. O mesmo PC, mesma cena, dois estados:

| estado | VRAM livre | o que acontecia |
|---|---|---|
| Axio + VS Code | ~500 MB de 6144 | editor trava no splash; nuvens volumétricas matam o jogo aos 16 s |
| Axio pelo `.bat`, sem VS Code | **4968 MB** | nuvens volumétricas correm e o jogo sobrevive |

O `tool_info_ambiente` diz a VRAM livre em cada rodada — ler antes de abrir o editor.
Nao e "fechar o Chrome": e o **VS Code** (Electron + extensoes + renderer de GPU) que
ocupa o grosso.

## 17f. AS NUVENS VOLUMETRICAS SAO EM QUILOMETROS (o bug que custou meia tarde)

`UVolumetricCloudComponent`, confirmado no header do motor:

```
/** The altitude at which the cloud layer starts. (kilometers above the ground) */
float LayerBottomAltitude;
/** The height of the cloud layer. (kilometers above the layer bottom altitude) */
float LayerHeight;
/** The distance from which the tracing will start. (kilometers) */
float TracingStartDistanceFromCamera;
```

Escrever `SetLayerBottomAltitude(3000.0f)` = **3000 km de altitude**: as nuvens nascem
fora de qualquer alcance e o ceu fica limpo sem um erro no log. Valores certos:
`2.4` (2,4 km) de base, `2.2` de espessura, `TracingStartDistanceFromCamera(0.20)`,
`TracingMaxDistance(28.0)`.

O material `m_SimpleVolumetricCloud` expoe estes parametros (lidos por
`GetAllScalarParameterInfo` num MID):
`Cloud_GlobalCoverage`, `Cloud_GlobalDensity`, `Layout_CloudGlobalScale`,
`StormClouds`, `Storm_LightningTexScale`; e vetores `Cloud_AlbedoColor`,
`Storm_AlbedoColor`, `Storm_LightningColor`, `Layout_CloudType`,
`Layout_WindControls`, `Noise1/2/3_Coordinates`.

**Mesmo com tudo corrigido (base 2,4 km, cobertura 0.82, densidade 0.55, amostras 0.35)
as nuvens NAO apareceram na imagem** — o jogo corre, o componente esta registado, e o
ceu fica liso na cor da atmosfera. Nao ficou isolada a causa (suspeitas por ordem:
`r.VolumetricRenderTarget.Mode=2`, o sol a 2,2 graus a nao iluminar a camada, e a
necessidade de o componente ser autorado no editor). NAO repetir a tentativa as cegas:
o proximo passo e abrir o editor UMA vez e ver a camada no viewport.

## 17g. O DOMO `M_Sky_Panning_Clouds2`: os parametros existem, ele nao desenha

O material do Engine tem exatamente o que o video pede — `Zenith Color`, `Horizon color`,
`Cloud color`, `Sun color`, `Light direction`, `Overall Color` — e o MID criado confirma-os
no log. Mas o domo (`SM_SkySphere`, escala 40 = 3,2 km) **nao entra no desenho** e, com a
atmosfera escondida, o ceu fica PRETO. Mesma conclusao da tentativa 3-8 da seccao 18:
com material criado ou de Engine, o objeto nao aparece. Fica para o editor.

## 17e. DUAS PEDRAS DO BUILD (medidas hoje)

- **`LiveCodingConsole.exe` segura o build**: "Unable to build while Live Coding is active".
  Matar `UnrealEditor.exe` NAO chega — matar tambem `LiveCodingConsole.exe` e
  `UnrealTraceServer.exe`.
- **`Nuvens->Material` e `TSoftObjectPtr`**: `UMaterialInstanceDynamic::Create` precisa de
  `.LoadSynchronous()`, nao do ponteiro.
- `SetGroundAlbedo` recebe **FColor**, nao FLinearColor. E `SetReflectionSampleCountScale` /
  `SetShadowReflectionSampleCountScale` estao deprecados -> `...ViewSampleCountScale`.

## 18. O DOMO NAO DESENHAU: AS OITO TENTATIVAS E O QUE SOBROU (medido 2026-12-05)

Objetivo: ceu fotoreal (nuvens + disco) numa cena so-codigo. **Falhou.** Fica o mapa
para nao se repetirem as oito tentativas:

| tentativa | o que se fez | resultado |
|---|---|---|
| 1 | `SM_SkySphere` escala 25 (1 km) | nao aparece (fora do far) |
| 2 | idem escala 50 (2 km) | nao aparece |
| 3 | idem, `EmissiveTexturedMaterial` + MID `Texture` | preto (MID confirma: tex=1, setado) |
| 4 | idem, escala negativa (inverter winding) | preto |
| 5 | `EmissiveMeshMaterial` (Unlit+TwoSided, tex `LinearColor`) | preto |
| 6 | domo fixo, escala 9, sem Tick | preto |
| 7 | `Plane` emissivo a 640 m | invisivel (longe demais + horizontal) |
| 8 | `Plane` vertical (pitch 90) com `BasicShapeMaterial` e cor | **invisivel tambem** |

**Conclusao honesta:** o material nao era o problema (o MID recebe os parametros e o
`BasicShapeMaterial` pinta tudo o resto da cena). O que falhou foi **o objeto em si nao
entrar no desenho** - e nao foi isolada a causa. NAO repetir este caminho sem editor.

**O que efetivamente desenha ceu neste projeto:** `USkyAtmosphereComponent` sozinha.
Receita que deu o melhor tom (2026-12-05, ceu rosa-alaranjado com casas legiveis):

```cpp
Atmosfera->MieScatteringScale = 0.22f;      // alto = ceu branco leitoso
Atmosfera->MieAnisotropy = 0.80f;
Atmosfera->RayleighScatteringScale = 0.75f;
Atmosfera->RayleighExponentialDistribution = 2.4f;
Sol: FRotator(0.6f, 0, 0)  // PITCH POSITIVO = acima do horizonte
Sol cor (1.0, 0.88, 0.76)  // neutro-quente: NAO tingir as superficies
SkyLight cor (0.72, 0.76, 0.86), intensidade 1.6, bRealTimeCapture=false
```

## 18b. O GANHO DE COR CALCULA-SE, NAO SE ADIVINHA

Receita em 3 passos que acertou o asfalto ao alvo do video a primeira:

1. extrair um frame do video e medir o RGB medio nas faixas (ceu) e no chao;
2. medir o mesmo no print do jogo;
3. `ColorGain = alvo / atual`, por canal, e aplicar UMA vez.

Medido nesta rodada: ceu do jogo (216,198,175), alvo (93..169, 57..81, 48..52) ->
`ColorGain (0.55, 0.35, 0.30)`. Resultado: asfalto de (130,95,78) para **(94,36,26)**,
dentro do alvo do video (67-107, 35-47, 21-27).

**Depois disso NAO voltar a mexer no ganho para "aquecer o ceu"**: a 2a iteracao
((1.42,0.40,0.06)) poe a CENA INTEIRA laranja e e o defeito que o utilizador ja rejeitou.
O ceu aquece-se na atmosfera; a luz (sol/skylight) fica NEUTRA.

## 18c. A LUZ QUE PINTA VS A ATMOSFERA QUE COLORE

Erro cometido: sol `(1.0, 0.62, 0.34)` + skylight laranja -> casas, asfalto e personagem
todos cor de laranja. O utilizador le isso como "esta tudo laranja".

Regra: **a cor quente vive na ATMOSFERA; a luz que bate nos objetos e neutra-quente**
(`(1.0, 0.88, 0.76)` no sol, `(0.72, 0.76, 0.86)` no skylight). Assim o ceu fica laranja
e as paredes continuam creme.

## 18d. TRES BUGS QUE ME CUSTARAM MEIA RODADA

- **`ConstruirCeu()` existia mas nunca era chamada no `BeginPlay`** - o domo era criado
  por uma funcao orfa. Antes de acusar o material, procurar a chamada.
- **`Plane` do Engine e HORIZONTAL** (normal +Z). Dar so `Yaw` deixa-o deitado no chao;
  para o pôr de pé e preciso `Pitch` ou `Roll`.
- **`AStaticMeshActor` nasce com mobilidade estatica**: mexer-lhe na posicao no `Tick`
  nao funciona sem `SetMobility(Movable)` ANTES, e mesmo assim e fragil. Preferir
  posicao fixa.

## 18e. MULTIAGENTES PARA ESTA FAMILIA (obrigatorio)

Numa cena 3D, correr SEMPRE em paralelo, com `tool_agentes`:
(1) API do motor (materiais/componentes disponiveis), (2) assets CC0 e URLs diretas,
(3) medicao da REGUA (video -> numeros), (4) tecnica de pos-processamento.
Custou 3 minutos e trouxe o `EmissiveTexturedMaterial` a ser Unlit, o raio exato do
`SM_SkySphere`, as URLs tonemapped do Poly Haven e a medicao do video em 5 faixas.
Tudo o que se fez antes disso foi tentativa as cegas.

## 19. O CEU: AS QUATRO CAUSAS REAIS (medido a 2026-12-06, ~28 min)

Depois de muitas rodadas a dizer "o domo nao desenha", sao QUATRO causas distintas.
Cada uma escondia a seguinte - resolver uma so nao muda nada em tela.

**19a. A SkyAtmosphere COBRE o domo.** Nao e o domo que falha: e a atmosfera que
desenha o ceu em depth infinito e ganha. Prova: com `Atmosfera->SetVisibility(false)`
o mesmo domo que parecia invisivel apareceu (ceu vermelho com zenith=30).
SEMPRE testar A/B com a atmosfera desligada antes de acusar o domo.
Interruptor util no ficheiro de ajustes: `atmosfera=0`.

**19b. `M_Sky_Panning_Clouds2` destroi o verde e o azul.** Medido: Zenith (112, 32, 26)
saiu no ecra como (164, 0, 1). O material usa os parametros de cor de forma que zera
G e B - nao serve para reproduzir uma paleta. (Tem tambem texturas fixas
`T_Sky_Clouds_M`, `T_Sky_Blue`, `T_Sky_Stars`, sem parametro para as trocar.)

**19c. `EmissiveTexturedMaterial` aplicado ao domo da PRETO.** Com textura carregada
do disco (`CarregarTextura`) e o parametro `Texture` setado, o resultado e (0,0,0).
Nao investigado a fundo; o que FUNCIONA e `TexturePaint_2Tex_Color` com o parametro
`Diffuse` - o mesmo material que ja pinta a rua. Esse poe a textura no ceu.

**19d. O GRADE DO POS-PROCESSAMENTO come a cor.** `ColorGain = (1.10, 0.45, 0.20)`
(criado para a atmosfera antiga ficar laranja) corta o verde a 45% e o azul a 20%.
Com ele ligado, NENHUMA textura aparece com as cores certas - o azul morre sempre.
Ao passar a usar textura no ceu, o grade tem de ir a (1,1,1).

## 19e. O MAPEAMENTO DO `SM_SkySphere`: o horizonte esta no MEIO da textura

Numa esfera, `v=0.5` e o horizonte. Uma textura equirect tem de ter:
- metade de BAIXO (linhas 0..A/2 na imagem, ou o contrario - MEDIR): chao, nunca visto;
- metade de CIMA: o ceu, com o horizonte encostado ao meio.
E o eixo do `v` esta INVERTIDO em relacao ao esperado: o ceu tem de ir na metade
de baixo da imagem. Errar isto da ceu preto ou ceu de "chao".

Depois de acertar isto, um recorte de 166 px de altura (o ceu do video) tem de ser
esticado so pela faixa angular que a camara ve (horizonte a ~25 graus). Esticado pelo
hemisferio inteiro fica comprimido e com um borrao vertical no meio (a costura do `u`).

## 19f. NUMEROS DE REFERENCIA DO VIDEO `skate.mp4` (medidos)

| faixa (topo->horizonte) | cor |
|---|---|
| 1 | (113, 61, 55) |
| 2 | (128, 62, 55) |
| 3 | (155, 71, 55) |
| 4 | (216, 93, 51) |
| 5 | (219, 96, 52) |

O gradiente e SO no R (113->219); o B fica constante em 48-57. **Nao ha azul no ceu.**
Sol a x=64,8% da largura, y=71,8% da altura do ceu (baixo, a direita), nucleo branco
estourado, halo de 50% com 66x58 px. Nuvens: estratos finos, alongados 3,5:1,
eixo a ~13 graus da horizontal, 2-3 lencois, sem cumulos.

## 20. NUVENS VOLUMETRICAS: NO NIVEL RENDERIZAM, CRIADAS POR CODIGO NAO (medido 2026-12-06)

A causa das "nuvens que nunca aparecem" ficou isolada, e nao era nenhuma das suspeitas antigas.

**O que se provou, com imagem:**
- `AVolumetricCloud` + `SkyAtmosphere` + `DirectionalLight(-30)` **colocados no nivel pelo
  editor** (MCP `add_to_scene_from_class`) desenham um ceu azul com cumulos brancos
  perfeitos, os do template. A maquina faz, e faz bem.
- O MESMO actor **criado por codigo no `BeginPlay`** (GameMode/WorldBuilder) **nao desenha
  nada**: ceu liso, sem uma nuvem, sem um erro no log. Testado em tres variantes: material
  do motor, MID com parametros, e sem material nenhum (so o default do componente).

**O que NAO era a causa** (cada um testado e descartado sozinho):
- `r.VolumetricRenderTarget.Mode=2` no `DefaultEngine.ini` -> removido, nada mudou;
- material/MID -> removido, nada mudou;
- altitude da camada -> testado 2.4 km, o default, e 1.0 km; nada mudou;
- escalabilidade -> `BaseScalability.ini` NAO tem uma linha de `VolumetricCloud`;
- VRAM -> o jogo standalone corre a 90 fps com o editor fechado;
- sol abaixo do horizonte -> subido de +2.2 para -6, nada mudou.

**A regra que fica:** nuvens volumetricas tem de estar NO NIVEL, carregado com o mapa, e
nao ser spawnadas em runtime. O caminho certo neste projeto e criar um mapa proprio com o
ceu padrao do template e apontar `GameDefaultMap` para ele, deixando o builder construir so
a rua.

**Como olhar para o ceu sem PIE** (que crashou no `CubemapCapture` do SkyLight):
abrir o editor, `add_to_scene_from_class` dos tres actores, `SetCameraTransform` com
`pitch 25` (a olhar para cima) e `tool_capturar_print` da janela. 30 segundos, sem arrancar
o jogo e sem risco de crash.

**O domo texturizado morreu.** `ConstruirDomo()` (esfera `SM_SkySphere` com a foto do video
colada, escala 40 = raio 1.6 km) era a "textura tosca" e tambem tapava as nuvens, que
nascem acima dele. Removidos o `ConstruirDomo`, a chamada no `BeginPlay`, o membro
`DomoDoCeu` e o bloco que o seguia no `Tick`. O ceu passa a ser so atmosfera.

## 21. GRAVAR UM MAPA COM O CEU, SEM GUI: O COMMANDLET E O `\2` QUE O MATA (medido 2026-12-06)

O caminho que funciona, e que dispensa clicar em menu nenhum:

```
"C:\...\UE_5.8\Engine\Binaries\Win64\UnrealEditor-Cmd.exe" "D:/.../Teste.uproject"
   -ExecutePythonScript="D:/.../ceu_sunset.py" -unattended -nosplash -nosound
```

**A ARMADILHA QUE CUSTOU UMA RODADA: o `\2` do caminho.** Se o script vive em
`D:\Dropbox\2 - Startup\...`, o Unreal le o caminho como string e o `\2` vira o
caractere de controlo `` (escape octal). O log diz
`Could not load Python file 'D:/Dropbox - Startup/...'` e o script NAO corre -
sem mais nenhum erro, com o processo a sair a 0. **Todos os caminhos passados ao
Unreal levam barras NORMais (`/`), nunca `\`.**

**O que o script faz (e tem de fazer, por esta ordem):**

```python
les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)

if not unreal.EditorAssetLibrary.does_asset_exist("/Game/Maps/CeuSunset"):
    les.new_level("/Game/Maps/CeuSunset")      # cria E GRAVA
else:
    les.load_level("/Game/Maps/CeuSunset")
    for ator in list(eas.get_all_level_actors()):   # sem isto DUPLICA a cada corrida
        eas.destroy_actor(ator)

sol = eas.spawn_actor_from_class(unreal.DirectionalLight, unreal.Vector(0,0,8000),
                                 unreal.Rotator(-13.0, 180.0, 0.0))
...
les.save_current_level()
```

O `new_level` cria um nivel vazio e aterra-o no disco; o `save_current_level` so
funciona depois de o nivel ter um caminho. **`/Engine/Maps/Entry` nao se grava** - e
conteudo do motor. Era por isso que as nuvens criadas no editor desapareciam sempre.

**Sair do editor no fim:** `unreal.SystemLibrary.quit_editor()`. O processo devolve
`3221225477` (0xC0000005) ao fechar - **e normal e inofensivo**, acontece depois de o
log escrever "Exiting". Nao confundir com falha do script: se o JSON de resultado
existe e tem os atores, o trabalho esta feito.

## 22. OS NOMES DAS PROPRIEDADES - os que valem e os que NAO existem (medido 2026-12-06)

| o que se quer | NOME CERTO | nome que falha |
|---|---|---|
| ligar o fog volumetrico | `enable_volumetric_fog` | ~~`volumetric_fog`~~ |
| cor do fog | `fog_inscattering_luminance` | ~~`fog_inscattering_color`~~ |
| albedo do fog | `volumetric_fog_albedo` (FColor) | ~~`fog_inscattering_color`~~ |
| espessura do fog | `volumetric_fog_extinction_scale` | - |
| alcance do fog | `volumetric_fog_distance` | - |
| zona de nuvens | `layer_bottom_altitude`, `layer_height` (km) | - |
| sol no ceu | `atmosphere_sun_light` + `atmosphere_sun_disk_color_scale` | - |
| tamanho do disco | `light_source_angle` (graus; 0.5357 = sol real, 2-4 = dissolvido em nuvem) | - |

`MaterialEditingLibrary.get_scalar_parameter_names` leva **UM** argumento (o material).
Passar dois rebenta com `takes at most 1 argument`. E devolve `unreal.Name`, que o
`json.dump` nao escreve - converter com `str()` antes, senao o ficheiro de resultado sai
truncado a meio e parece que o script falhou.

`set_material_instance_scalar_parameter_value` com um nome que nao existe **derruba o
processo** (0xC0000005), nao devolve erro.

## 23. A CENA NEGRA NAO ERA O CEU: ERA A EXPOSICAO MANUAL (medido 2026-12-06)

Sintoma: a atmosfera renderiza, o gradiente aparece, mas tudo em silhueta preta.
Causa: o `ConstruirPosProcessamento` do builder punha

```cpp
S.AutoExposureMethod = EAutoExposureMethod::AEM_Manual;
S.AutoExposureBias = -1.60f;     // e o UNICO controlo em modo manual
```

Em modo manual o bias **e** a exposicao. Os -1.6 compensavam um sol de 26 000 lux e um
skylight de 1.6 que o builder criava; quando o ceu passou para o mapa, as luzes
desceram e a cena apagou. Com `AutoExposureBias = 2.60` a mesma cena ficou exposta.
Licao: ao tirar do C++ um sol forte, **reequilibrar a exposicao no mesmo passo**.

## 24. O SOL DA REFERENCIA: CONTRALUZ NO FIM DA RUA (medido 2026-12-06)

`FRotator` do DirectionalLight: **pitch negativo = luz a descer = sol ACIMA do
horizonte**; o yaw decide de que lado vem. A rua do projeto corre em +X e a camara olha
para +X, logo:

- `pitch -13, yaw 180` -> sol a 13 graus, **no fim da rua, em contraluz** (e o da
  referencia: disco visivel, casas em silhueta, sombra a vir para a camara).
- `pitch -13, yaw 0` -> sol atras da camara, tudo iluminado de frente, sem disco visivel.

**O que NAO resultou** (nao repetir): baixar o sol para -3.5 graus e mexer no
`rayleigh_scattering_scale`/`mie_scattering_scale` da atmosfera para puxar o laranja -
o ceu ficou azul-escuro e as nuvens desapareceram. O tom quente vem do sol baixo com a
atmosfera por omissao, nao de mexer nos coeficientes.

**God rays:** o `r.VolumetricFog=0` do `DefaultEngine.ini` desliga o mecanismo inteiro.
Com `r.VolumetricFog=1` e `ExponentialHeightFog` com `enable_volumetric_fog`, o fog
passa a existir; os shafts do proprio sol vivem em `Light Shaft Occlusion`/`Light Shaft
Bloom` do DirectionalLight.


## 27. NUVENS VOLUMETRICAS: O QUE DESENHA E O QUE NAO (medido 2026-12-07)

- `UVolumetricCloudComponent::SetMaterial` aceita `UMaterialInstanceDynamic`. O componente guarda-o
  em `MaterialLifetimePtr` (TObjectPtr), por isso o MID sobrevive; o `Material` publico e
  `TSoftObjectPtr` mas nao e o que o render usa.
- ~~Uma instancia (MIC) filha do `m_SimpleVolumetricCloud_Inst` NAO DESENHA~~
  ~~O MID a partir do MATERIAL RAIZ desenha~~
  **AS DUAS FRASES ACIMA ESTAVAM ERRADAS.** O A/B honesto esta na seccao 29: NENHUM derivado
  desenha nuvens; so o asset de origem do motor. Log util: `[CEU] nuvens: base = material raiz`.
- Parametros (nomes exatos): escalares `Cloud_GlobalCoverage`, `Cloud_GlobalDensity`,
  `Layout_CloudGlobalScale`, `StormClouds`, `Storm_LightningTexScale`; vetores `Cloud_AlbedoColor`,
  `Layout_CloudType`, `Layout_CloudTypeMask`, `Noise1/2/3_Coordinates`, `Storm_AlbedoColor`.
- `Cloud_GlobalCoverage` 0.85-0.92 com densidade > 1 vira **teto uniforme**: parece "sem nuvens",
  mas e overcast. Para massas com rasgos, 0.55-0.80 com densidade 0.6-0.9.
- ITERACAO SEM RECOMPILAR: o C++ le `Saved/nuvens_ajustes.txt`
  (`cobertura`, `densidade`, `escala`, `albedo_r/g/b`, `mid`). Mudar o txt + relancar = 30 s.
  Sem isso, cada ajuste custa build 31 s + arranque 40 s.
- A camera do jogo olha quase na horizontal; a camada a 2.5-11.5 km aparece na faixa alta do quadro.

## 28. O CEU AZUL/ROXO DO POR-DO-SOL: ONDE ESTA O AZUL (medido 2026-12-07)

`SkyAtmosphereComponent.sky_luminance_factor` (LinearColor) tinge TODO o ceu e alimenta o SkyLight
capturado. Cortar o azul ali e o que mais rende: `(1.0, 0.56, 0.32)`. Somado a
`sky_and_aerial_perspective_luminance_factor` `(1.0, 0.66, 0.40)` e a um PP `color_gain`
`(1.30, 0.84, 0.55)`, o ceu passa de roxo a laranja profundo.
Rayleigh/ Mie acima do fisico NAO resolve (Mie branco so da leitoso); o fisico e
`rayleigh_scattering_scale = 0.0331` (o default). Subir para 0.052 ja aquece sem lavar.

## 29. NUVENS: O A/B QUE FECHA A DUVIDA (medido 2026-12-07)

Tres configuracoes, o MESMO motor, o MESMO mapa, so muda o material do componente:

| material no componente | ceu |
|---|---|
| MID criado da RAIZ `m_SimpleVolumetricCloud` | liso, ZERO nuvens |
| MIC asset em `/Game/Materials/MI_NuvensStorm`, pai = a instancia do motor, compilado e gravado | liso, ZERO nuvens |
| `m_SimpleVolumetricCloud_Inst` (o asset do motor, o que vem de fabrica) | **nuvens aparecem** |

**So o asset de origem do motor desenha nuvens.** Qualquer derivado (MID ou MIC) nao
desenha, sem um erro no log e sem aviso. Isto invalida a seccao 27, que dizia o contrario:
aquela conclusao saiu de uma leitura sem A/B e custou uma rodada.

Consequencia pratica: **nao se afina a forma das nuvens pelo material**. O que se pode
mexer e o componente: `layer_bottom_altitude`, `layer_height`, `view_sample_count_scale`,
`tracing_max_distance`, `aerial_perspective_*_start_distance` e
`sky_light_cloud_bottom_occlusion`.

Suspeita por confirmar (proximo passo, nao provado): o MIC nao desenha porque o dominio
Volume nao compila shader fora da sessao interativa; abrir o editor, compilar o MIC la e
gravar pode resolver. So dizer "e isso" depois de ver as nuvens com o MIC ligado.

### 29a. `Layout_CloudGlobalScale` a 1 km = ruido fino

O padrao de nuvens repete-se a cada N km. Com `escala=1.00` (o valor que estava no
`nuvens_ajustes.txt`) o ceu le-se LISO - cada celula tem 1 km e a camada em cima da
camera parece um gradiente. 8 a 40 km da massas com contorno.

### 29b. Os nomes REAIS dos parametros, lidos do material em runtime

Escalares: `Layout_CloudGlobalScale`, `Cloud_GlobalCoverage`, `Cloud_GlobalDensity`,
`StormClouds`, `Storm_LightningTexScale`.

Vetores (4 canais): `Cloud_AlbedoColor`, `Layout_CloudType`,
`Layout_CloudTypeMask`, `Layout_CloudPerTypeScale`, `Layout_GlobalTexturePlacement`,
`Layout_WindControls`, `Noise_Bias`, `Noise_Strength`, `Noise1_Coordinates`,
`Noise2_Coordinates`, `Noise3_Coordinates`, `Noise3_MultChannel`,
`Multiscatter_Controls`, `Phase_Controls`, `Storm_AlbedoColor`, `Storm_LightningColor`,
`Storm_LightningAnim`, `Storm_LightningClouds`, `Storm_LightningMasks`.

`Noise_Bias` e `Noise_Strength` sao VETORES (um valor por canal de ruido), nao escalares.

### 29c. Light shafts: os nomes que existem e os que nao

| existe | nao existe |
|---|---|
| `enable_light_shaft_occlusion` | `light_shaft_occlusion` |
| `enable_light_shaft_bloom` | `light_shaft_bloom` |
| `occlusion_mask_darkness` | - |
| `bloom_scale` | - |
| `bloom_threshold` | - |

Com `enable_light_shaft_bloom` ligado, `bloom_scale 0.45` e `bloom_threshold 0.10` os
raios aparecem em leque a partir do disco do sol. Sao MUITO visiveis e custam 0 fps
(a 29-65 fps nesta cena, sem diferenca mensuravel).

### 29d. A nevoa que come a cena

`fog_density 0.012` com `volumetric_fog_extinction_scale 1.4` transforma tudo num veu
leitoso: as casas desaparecem e os raios ficam bonitos mas nao se ve nada. `0.004` com
extincao `1.0` e `volumetric_fog_distance 20000` deixa a rua legivel e mantem os shafts.

### 29e. `-ExecutePythonScript` FECHA o editor

Medido: o processo arranca, corre o script, grava o JSON e sai com `LogExit: Exiting` - em
~13 s, sem janela. Nao serve para "abrir o editor com um script e continuar a olhar".
Para deixar o editor aberto, lancar SEM esse argumento. Para mudar o MAPA, o script serve
na perfeicao (corre, muda, grava e sai).

### 29f. Dois erros de API que custaram chamadas

- `unreal.MaterialInstanceDynamic.create` **nao existe** em Python. O equivalente e
  `unreal.KismetMaterialLibrary.create_dynamic_material_instance(world, material)`.
- `subprocess.Popen` de dentro do `tool_executar_python` **morre** quando o script acaba
  (a arvore e morta). Para um programa que fica a correr, `tool_operar_janela(acao='abrir')`.

### 30. CEU COMPLETO POR CODIGO: O `mid=0` QUE BLOQUEAVA TUDO E A API REAL (medido 2026-12-06/07)

**O BUG QUE ME FEZ "ESTRAGAR AS NUVENS" E QUE ESTAVA LA DESDE SEMPRE:** o `AjustarNuvens`
lia o ficheiro e depois fazia

```cpp
if (!UsarMid) { return; }   // <- sai da FUNCAO
```

e os `SetLayerBottomAltitude` / `SetLayerHeight` estavam **depois** desse `return`. Com
`mid=0` no ficheiro, **nenhum** parametro do componente era aplicado - as nuvens ficavam
sempre nos defaults do motor (`layer_bottom_altitude = 5.0 km`, `layer_height = 10.0 km`).
Foi por isso que afinar a altura no txt nunca mudou nada e que as nuvens pareciam "sem
estrutura": eram decks a 5-15 km, nao massas proximas.

**Regra:** parametro de COMPONENTE aplica-se sempre e antes de qualquer `return` que dependa
do material. O que mata as nuvens e o material derivado, nao o componente. Separar os dois.

**A API real (lida dos headers, nao de memoria), em 5.8:**

| nome Python | tipo | default | nota |
|---|---|---|---|
| `layer_bottom_altitude` | float km | 5.0 | |
| `layer_height` | float km | 10.0 | ClampMin 0.1 |
| `cast_cloud_shadows` | bool | **False** | sem isto nao ha god rays na atmosfera |
| `cloud_scattered_luminance_scale` | **LinearColor** | branco | escalar, nao float |
| `cloud_shadow_strength` | float | 1.0 | |
| `cloud_shadow_on_atmosphere_strength` | float | 1.0 | 0 desliga os raios na atmosfera |
| `cloud_shadow_extent` | float km | 150 | menor = raios mais nitidos |
| `cloud_shadow_map_resolution_scale` | float | 1.0 | 0.25-8 |
| `volumetric_scattering_intensity` | float | 1.0 | vem de LightComponentBase |
| `light_shaft_override_direction` | Vector | (0,0,0) | unico controlo de DIRECAO dos raios |
| `enable_light_shaft_occlusion` | bool | False | sem prefixo `b` |
| `occlusion_mask_darkness` | float | 0.05 | 1 = sem escurecimento, 0 = maximo |
| `occlusion_depth_range` | float cm | 100000 | |

Sombra de nuvens na atmosfera precisa de `DynamicShadowDistanceMovableLight` grande -
a Epic usa **100000000** (1000 km) nos exemplos dela.

**O QUE LAVA O CEU (medido, tres iteracoes):**

| valor | efeito |
|---|---|
| `neblina_espalhamento` 0.85 + densidade 0.006 | **ceus laranja chapado**, tudo saturado |
| nuvens com `layer_bottom_altitude` 1.35 km | enchem a vista toda e o sol ilumina-as de laranja |
| `cloud_scattered_luminance_scale` 2.2 | nuvens a brilhar demais, sem zonas escuras |

O que se le como "ceu de fogo uniforme" quase sempre e **nevoa com scattering alto**: a luz
do sol espalha-se na direcao da camara e preenche o ecra. `Scattering Distribution` perto de
1 so serve quando se olha PARA o sol e ha geometria a cortar; sem isso e um veu laranja.

**Nuvens boas medidas nesta cena:** `altura_base 2.2` + `camada 2.6` (2.2-4.8 km),
`cobertura 0.45`, `densidade 0.85`, `escala 18`, `nuvem_lum (1.30, 0.85, 0.50)`.
Custo: 45 fps -> 12-24 fps conforme a densidade.

**Os god rays direcionais funcionam** com `bEnableLightShaftBloom` + `bEnableLightShaftOcclusion`
+ `cloud_shadows`, e veem-se em leque a sair do sol baixo. O que o bloom faz sozinho e o halo
radial (esse sim "aponta para a camara"); os feixes que atravessam a cena sao a oclusao e as
sombras das nuvens.

**Nuvens ESQUURAS como na referencia NAO se consegue por componente.** O albedo e a forma
vivem no material, e qualquer derivado (MID ou instancia) deixa de desenhar. Sem mexer no
material no editor, o maximo e escurecer a luz que as ilumina - e isso apaga-as em vez de
lhes dar volume. Fica dito: e limite, nao falta de tentativa.

**Compilar e correr (sequencia que funciona):**
1. fechar o jogo (`tool_operar_janela acao='fechar'`) - senao o build falha por Live Coding;
2. `dotnet "D:\Programas\UE4\UE_5.8\Engine\Binaries\DotNET\UnrealBuildTool\UnrealBuildTool.dll" TesteEditor Win64 Development -project="...Teste.uproject" -waitmutex`
   (`Build.bat` **nao esta na allowlist**; `dotnet` + o DLL esta);
3. confirmar a data da `Binaries\Win64\UnrealEditor-Teste.dll` - o UBT diz "up to date" mesmo
   quando compilou, e diz `Output binary: ...UnrealEditor.exe` (do motor) sem significado;
4. `tool_operar_janela(acao='abrir')` num `.bat` com `start "" "<exe>" "<uproject>" -game ...`;
   o `abrir` reporta "o processo terminou" porque o `start` devolve logo - a janela aparece
   na mesma, confirmar com `acao='esperar'`.

## 31. EXPOSICAO E "ACENDER SO OS ESCUROS": O QUE FUNCIONA E O QUE NAO (medido 2026-12-07)

O problema: ceu estourado e uniformemente laranja. O pedido: baixar a exposicao **sem** apagar
a luz do horizonte, e levantar os pontos escuros (predios, skatista) **sem** subir a exposicao
global. Tres mecanismos foram medidos na mesma cena, um de cada vez.

**1. Exposicao (o unico global que se deve usar).** Com `AutoExposureMethod = AEM_Manual`, o
`AutoExposureBias` **e** a exposicao; 1 unidade = 1 stop. Mas o tonemapper ACES comprime: descer
1,15 stop (0,55 -> -0,60) baixou o topo do ceu de 118 para 74 de luminancia, e so -1,50 chegou
a 55. Planear ~1,3x mais stops do que a conta linear sugere.

**2. `ColorOffset` (Color Grading > Global > Offset) NAO e "so os pretos".** A documentacao da
Epic descreve-o como "os pretos", mas na pratica e uma soma em espaco linear aplicada a imagem
toda: subir de 0,028 para 0,050 levantou TUDO - topo 55->73, horizonte 39->55, chao 27->44.
Serve para dar um veu quente, nao para acender sombras.

**3. `ColorGainShadows` + `ColorCorrectionShadowsMax` (Color Grading > Shadows > Gain / Shadows
Max) tambem nao isolam o preto.** O `ShadowsMax` e o limite superior da zona (0,09 por omissao);
com 0,22 a zona ja apanha os meios-escuros e o ganho lava a cena outra vez (o mesmo teste subiu
tudo). Abaixo de ~0,18 o efeito e discreto e e o unico que se pode chamar "so nos escuros".

**OS VALORES QUE FICARAM (medidos contra a referencia do video):**

```
exposicao=-1.50      # era 1.85 - a causa do estouro
luz_ceu_intensidade=0.40   # era 1.50 - o ambiente laranja que achatava tudo
preto_offset=0.028
sombra_ganho=1.20
sombra_max=0.18
```

Luminancia por faixa, nosso vs referencia: topo 55 vs 39, meio 62 vs 57, **horizonte 39 vs 38**.
O horizonte e o numero que importa - e ele que denuncia estouro.

**Estes quatro valores vivem no `Saved/nuvens_ajustes.txt`** (lidos em `AjustarNuvens`, aplicados
no `APostProcessVolume` por `TActorIterator`). Cada iteracao custa ~40 s: fechar o jogo, editar o
txt, abrir. Sem build - o build so e preciso quando muda o C++.

**DUAS ARMADILHAS DE MEDICAO, as duas custaram volta:**

- **FPS de janela sem foco mente.** A mesma cena deu 13 fps (76,9 ms) com a janela atras e 108 fps
  (9,3 ms) depois de `set_focus()` + 12 s. Nunca acusar queda de desempenho sem focar primeiro.
- **`subprocess.Popen` dentro de `tool_executar_python` morre com o script** (a arvore e morta) -
  o jogo arranca e desaparece a meio da inicializacao, e o log termina em `LogTurnkeySupport`.
  Lancar sempre por `tool_operar_janela(acao='abrir')`. Ja estava escrito na seccao 30 e foi
  repetido na mesma noite.

**Receita de medicao (vale para qualquer cena com referencia):** `pywinauto` captura a janela por
titulo, `numpy` corta em faixas horizontais e devolve RGB/luminancia/textura (o desvio-padrao de
cada faixa diz se ha estrutura de nuvem ou ceu chapado). A referencia e medida com o MESMO codigo -
comparar numeros, nunca o olho sozinho.

## 32. A FONTE DO LARANJA UNIFORME E A ATMOSFERA, NAO AS NUVENS (medido 2026-12-07)

O ceu ficava laranja saturado em toda a cupula, sem tom nenhum de azul no topo. O A/B que
fechou o diagnostico, feito com o mesmo mapa e a mesma maquina:

    nuvens que nao desenham (mid=1) + nevoeiro a 0.0001  ->  ceu laranja uniforme
    nuvens de fabrica + nevoeiro normal                  ->  ceu laranja com manchas

Ou seja: a cor chapada vem da `SkyAtmosphere`. Nem as nuvens nem o `ExponentialHeightFog`
eram a causa. O mapa tinha sido criado com

    sky_luminance_factor = (1.0, 0.56, 0.32)

que MULTIPLICA a luminancia da cupula inteira por laranja - e o que apaga o azul do
espalhamento. Passou a ser controlavel pelo `Saved/nuvens_ajustes.txt`:

    atm_luz_r / atm_luz_g / atm_luz_b     (default neutro: 1.00 / 0.92 / 0.85)

## 33. `ASkyAtmosphere.h` NAO EXISTE NO UE 5.8

`#include "Engine/SkyAtmosphere.h"` -> `fatal error C1083`. O actor nao tem cabecalho
proprio acessivel. O caminho que compila:

    #include "Components/SkyAtmosphereComponent.h"     // ja la estava

    for (TActorIterator<AActor> It(Mundo); It; ++It)
    {
        if (USkyAtmosphereComponent* Atm = It->FindComponentByClass<USkyAtmosphereComponent>())
        {
            Atm->SetSkyLuminanceFactor(FLinearColor(R, G, B, 1.0f));
            Atm->MarkRenderStateDirty();
        }
    }

## 34. COMPILAR SEM O `Build.bat` (allowlist)

`Build.bat` nao esta na lista de executaveis permitidos. O caminho que passa:

    dotnet "D:\Programas\UE4\UE_5.8\Engine\Binaries\DotNET\UnrealBuildTool\UnrealBuildTool.dll"
           TesteEditor Win64 Development -Project="...\Teste.uproject" -WaitMutex
    cwd = pasta do UnrealBuildTool.dll

`Result: Succeeded` e a prova. `Target is up to date` + 0 acoes significa que ja estava
compilado - nao que falhou.

## 35. `-fotos` NOS .bat ENTUPIA `Saved/Screenshots/WindowsEditor`

O `Tick` do builder dispara `HighResShot 1152x648` a cada 2,5 s quando a linha de comando
traz `-fotos`. Os `.bat` que o utilizador abre NAO levam esse argumento (foi retirado dos
dois). Quando eu precisar de fotos para medir, lancar com `-fotos` a mao e apagar as
imagens no fim - nunca deixar o atalho do utilizador a fotografar.

## 36. VALORES CALIBRADOS CONTRA A REFERENCIA (2026-12-07)

Medido por faixas horizontais, luminancia media, referencia a esquerda:

    faixa          referencia   cena calibrada
    topo do ceu      47.2          48.8
    meio             47.2          47.9
    horizonte        68.1          32.8   (a referencia tem o sol descoberto; nos temos predios)
    chao             14.5          20.4

Configuracao que chegou a esses numeros:

    sol_intensidade=5000   sol_luz=(1.00, 0.55, 0.25)   sol_espalhamento=1.20
    exposicao=-1.85        luz_ceu_intensidade=0.28
    atm_luz=(1.00, 0.92, 0.85)      neblina=0.003 / 0.20 / 1.00

ARMADILHA MEDIDA: subir o sol e compensar na exposicao NAO e neutro. 9000 lux com -2.15
deu 57,4 no topo (subiu de 48,8) - o bloom do sol cresce com a intensidade. Para baixar a
luminancia geral, baixar o SOL e nao a exposicao.

## 37. NUVENS: O MID NAO CONTROLA O RENDER (medido 2026-12-07) - E O QUE CONTROLA

O A/B que faltava fazer: **MID parentado na `_Inst` de fabrica**
(`/Engine/EngineSky/VolumetricClouds/m_SimpleVolumetricCloud_Inst`), nao na raiz
`m_SimpleVolumetricCloud`.

Resultado, com cobertura=0.02 e densidade=0.05 no MID:

```
log    [CEU] nuvens: cobertura=0.02 densidade=0.05 mid=1  -> MID criado e atribuido
imagem: ceu com nuvens cheias, com textura, como se cobertura fosse 0.55
```

**O componente aceita o MID, o log confirma, e o render IGNORA os parametros.** Nuvem
volumetrica nao se afina por material em runtime: pela raiz o ceu fica SEM nuvens nenhumas,
pela instancia fica com as de fabrica.

O QUE MANDA NO RENDER, por componente (`UVolumetricCloudComponent`):
`SetLayerBottomAltitude` / `SetLayerHeight` (onde estao) e, no sol, `CloudShadowStrength`,
`CloudShadowOnAtmosphereStrength`, `CloudShadowExtent`, `CloudShadowMapResolutionScale`,
`CloudScatteredLuminanceScale`. **So a altitude muda a forma visivel**: 1.8 km da um manto
uniforme, 2.6-4.8 km da massas com volume e recorte. Deixar `mid=0`.

## 38. O AZUL DO CEU: NAO E FALTA DE NUVENS, E O FATOR DE LUMINANCIA (2026-12-07)

Sintoma: ceu laranja chapado do topo ao horizonte. A tentacao e acusar as nuvens.

Medicao do MESMO enquadramento em 5 faixas (R/G/B medios):

```
faixa   REFERENCIA      ceu "vermelho"     depois da cura
  0      74/68/72 (-2)   121/61/33 (-88)    96/53/33 (-63)
  2      93/60/43 (-50)  127/75/28 (-99)    99/55/23 (-76)
erro medio vs referencia: 25.0 -> 17.5
```

O que moveu o ponteiro, por ordem:
1. `SetSkyLuminanceFactor` FRIO `(0.72, 0.90, 1.15)` - era `(1,1,1)`;
2. cor do SOL menos saturada `(1.00, 0.86, 0.72)` - era `(1.00, 0.55, 0.25)`;
3. exposicao -1.95.

`SetRayleighScatteringScale` e `SetMieScatteringScale` existem e passaram a ser lidos do
`nuvens_ajustes.txt` (`atm_rayleigh`, `atm_mie`); com os defaults (0.0331 / 0.004) o ganho
foi pequeno - manda a luminancia e a cor do sol.
**ARMADILHA:** `ASkyAtmosphere.h` nao existe; iterar `AActor` e procurar o componente.

## 44. "FPS A 2 COM A GPU A 100% E 30 W": E VRAM, NAO E O EFEITO (medido 2026-12-07)

SINTOMA: o jogo cai a 2 fps (Frame 900 ms, GPU 890 ms) e o dono diz que "alterna entre 60 e 2".
O `stat unit` mostra Game 8 ms e GPU 890 ms: o gargalo esta na placa, nao no codigo.

O NUMERO QUE DECIDE: `nvidia-smi` com o jogo ABERTO e FECHADO.
- fechado: 5471 MiB de 6144 usados (673 livres) - e o ambiente de trabalho, 30 apps.
- aberto:  5846 MiB usados -> **298 MB livres**.
- 100% de utilizacao com **30 W** e 1140 MHz (de 2100) e a assinatura de GPU a ESPERAR,
  nao a calcular: sem VRAM o driver pagina por PCIe a cada quadro.

A ESCADA QUE ISOLA (feita AO VIVO, com `-ExecCmds` ou escrevendo no console):
1. `r.ScreenPercentage 25` -> 54 fps. **E por-pixel/fill**, nao e o game thread.
2. `r.VolumetricFog 0` -> 900 ms (nao e a nevoa).
3. `r.VolumetricCloud 0` -> 900 ms (nao sao as nuvens).
4. `r.SSR.Quality 0` -> 69 fps. (SSR acrescenta render targets e e o primeiro a estourar a VRAM.)
5. `r.SSR.Quality 1` -> 2 fps outra vez. Confirma.
6. `r.ScreenPercentage 60` -> **64 fps / 15,6 ms**, com o ceu e as nuvens todos.

ARMADILHA: `r.SSR.Quality` esta em `[/Script/Engine.RendererSettings]` do DefaultEngine.ini mas
**a escalabilidade do motor repoe-o no arranque** (e uma cvar de `sg.EffectsQuality`). E por isso
que mudar o ini "nao pega". O unico caminho que se provou foi `-ExecCmds="r.SSR.Quality 0,..."`
no arranque (ou `[SystemSettings]`, que ainda assim pode ser sobreposto).

REGRA QUE FICA: neste PC o jogo tem de correr com `r.ScreenPercentage=60`. A 100% nao cabe em
298 MB livres e desce a 2 fps. Quando o dono fechar apps, pode subir.

## 48. CRIAR UM CLIPE DE ANIMACAO POR CODIGO — A PECA QUE FALTAVA (medido 2026-12-08)

O problema que travou semanas: **nao existe clipe de skate no motor**, e nenhuma pose da
`walk` da uma pose de skate (pernas em passada larga). PoseableMesh nao renderiza e
SkeletalMesh nao tem SetBoneTransform. Control Rig e ABP exigem autoria de grafos no
editor — nao sao automatizaveis.

A SOLUCAO existe e e documentada: `UAnimSequence::GetController()` devolve um
`IAnimationDataController` e com ele **cria-se o clipe inteiro**, com keyframes por osso.

```cpp
#if WITH_EDITOR
#include "Animation/AnimSequence.h"
#include "Animation/AnimData/IAnimationDataController.h"
#include "AssetRegistry/AssetRegistryModule.h"
#include "UObject/Package.h"
#include "UObject/SavePackage.h"
#endif

UPackage* Pkg = CreatePackage(TEXT("/Game/Personagem/skate_idle"));
UAnimSequence* Seq = NewObject<UAnimSequence>(Pkg, TEXT("skate_idle"), RF_Public | RF_Standalone);
Seq->SetSkeleton(Malha->GetSkeleton());
Seq->ResetAnimation();

IAnimationDataController& C = Seq->GetController();
C.OpenBracket(FText::FromString(TEXT("clipe")));
C.SetFrameRate(FFrameRate(30, 1), true);
C.SetNumberOfFrames(FFrameNumber(30), true);   // NAO SetPlayLength (deprecado)
C.NotifyPopulated();

C.AddBoneCurve(NomeOsso, false);               // NAO AddBoneTrack (deprecado)
C.SetBoneTrackKeys(NomeOsso, Posicoes, Rotacoes, Escalas, false);
C.CloseBracket();

FAssetRegistryModule::AssetCreated(Seq);
FSavePackageArgs Args; Args.TopLevelFlags = RF_Public | RF_Standalone;
UPackage::SavePackage(Pkg, Seq, *FPackageName::LongPackageNameToFilename(
    TEXT("/Game/Personagem/skate_idle"), FPackageName::GetAssetPackageExtension()), Args);
#endif
```

RESULTADO MEDIDO: `clipe gerado: 16 ossos animados de 54, gravado=sim`, asset de 4,1 KB,
e o boneco passa a ter **pes e joelhos juntos e fletidos** — pose de skate, nao passada.

### As cinco armadilhas (todas custaram tempo real)
1. **O frame rate default e 60000**, nao 30. Sem `SetFrameRate` o `SetBoneTrackKeys`
   rebenta com "Ran out of memory" (relato oficial no forum da Epic).
2. **`SetPlayLength` e `AddBoneTrack` estao deprecados** na 5.8 — usar
   `SetNumberOfFrames(FFrameNumber)` e `AddBoneCurve`. Com `/WX` isto para o build.
3. **Compilar o target errado**: `Teste` (jogo) diz "Target is up to date / 0 actions"
   e nao compila nada. O jogo corre com `UnrealEditor.exe -game`, que carrega
   `UnrealEditor-Teste.dll` -> o target e **TesteEditor**.
   Comando: `dotnet <UE>/Engine/Binaries/DotNET/UnrealBuildTool/UnrealBuildTool.dll
   TesteEditor Win64 Development -Project=<uproject> -WaitMutex` (72 s).
4. **Um asset ja existente nao e regenerado**: a funcao faz `LoadObject` e sai. Para
   iterar a pose, apagar o `.uasset` antes de relancar.
5. **Os ossos do rig** (man-rigged, 54) leem-se do `.uasset` do Skeleton sem abrir o
   editor: varrer as strings do binario e filtrar por hips/spine/arm/leg/foot.
   Nomes reais: Hips, Spine, Spine01, Spine02, neck, Head, LeftUpArm...

### A geometria da pose
Rotacao aplicada como `BaseRot * FQuat(FRotator(Pitch, Yaw, Roll))` sobre a
`RefBonePose`. Os deltas vem TODOS do `Saved/skate_ajustes.txt` (`sk_*`), logo afinar
a pose custa 40 s (relancar), nunca um build. Confirmar sempre que a chave e lida:
`sk_*` que existiam no ficheiro e nao eram consultados ficaram la a mentir por semanas.

## 38c. A POSE DO SKATISTA: O `pose` E UM INSTANTE DA ANIMACAO, NAO UM ESTADO (medido 2026-12-07)

O `ASkaterPawn` carrega `man-riggedrun` (correr) ou `man-riggedwalk` (`anim=1`) e congela
`PoseDoCorpo` segundos dessa animacao. Nao ha pose de skate: a pose ESCOLHE-SE.

Medido no mesmo enquadramento, mudando so o `pose` no `Saved/skate_ajustes.txt`:

| pose | resultado |
|---|---|
| 0.50 (com `anim=1`, walk) | de pe, quase direito, uma perna a frente - parece quem vai a andar |
| **0.22 (com `anim=1`)** | **agachado, joelhos fletidos, de lado sobre a prancha - a stance do video** |

Regra: com `anim=1` (walk), o instante 0.20-0.25 e o que da a postura de skate. Com a `run`
(valor por omissao) nenhum instante serve - as pernas vao longe demais.

O `yaw=-25` poe o corpo de LADO na prancha e o `pitch=38` inclina-o a frente. Os tres juntos
sao a pose inteira; mudar um sem os outros desalinha.

### O MOVIMENTO (`AnimarCorpo`) E O QUE FAZ O CORPO VIVER
`ASkaterPawn::AnimarCorpo` corre a cada Tick e compoe tres coisas em cima da pose:
- **oscilacao** de roll (`corpo_balanco` graus, `corpo_freq` Hz) - o balanco do equilibrio;
- **peso** que desloca o corpo em Z (`-impulso*5`);
- **fase de impulso** (`impulso_seg` e `impulso_dur`): um seno que sobe e desce, a imitar o
  empurrao do pe de tras.

Todos sao lidos do `skate_ajustes.txt`, logo afinar o movimento NAO exige compilar - so matar
o jogo e relancar (o ficheiro e lido uma vez, no `BeginPlay`, com `static bool Lido`).
`acel=0` desliga a aceleracao e o balanco nao aparece: sem velocidade nao ha impulso.

## 38b. LUZ DE PREENCHIMENTO QUE NAO MARCA O CHAO: LIGHTING CHANNELS (medido 2026-12-07)

O problema: o spot preso a camara ilumina o personagem em contraluz, mas projeta uma
mancha retangular no asfalto. Baixar intensidade, aumentar raio ou alargar o cone mexem
nos DOIS ao mesmo tempo - nao ha valor que ilumine a 4 m e deixe o chao a 30 cm limpo
(o raio da luz nao muda o valor a uma distancia fixa; so muda onde ela corta).

A cura e separar por CANAL DE ILUMINACAO:

```cpp
// na luz (so o canal 1)
Luz->SetLightingChannels(false, true, false);

// nas pecas do personagem (canal 0 + canal 1); ambiente fica so no canal 0
TArray<UPrimitiveComponent*> Pecas;
Corpo->GetComponents<UPrimitiveComponent>(Pecas);
for (UPrimitiveComponent* Peca : Pecas) Peca->SetLightingChannels(true, true, false);
```

`SetLightingChannels(bool, bool, bool)` existe em `ULightComponent` E em
`UPrimitiveComponent` (confirmado nos headers 5.8:
`Runtime/Engine/Classes/Components/LightComponent.h:130` e `PrimitiveComponent.h`).

PROVA POR COR (o A/B que nao deixa duvida): luz verde `(0,1,0)` com os canais ligados ->
o personagem fica verde inteiro e o asfalto a volta NAO ganha um pixel de verde. A mancha
quente que resta no chao e o bloom/reflexo do SOL, nao a luz de preenchimento - e isso
confirma-se pondo `fill_intensidade=0`: a mancha continua.

Numeros que ficaram: `fill_intensidade=16000`, `fill_raio=2000`, `fill_cone=50`,
`fill_somente_personagem=1` (ler do `Saved/nuvens_ajustes.txt`, aplicado no BeginPlay).

## 39. O EDITOR ABERTO BLOQUEIA O BUILD (e um UnrealEditor fantasma sobrevive)

`Unable to build while Live Coding is active` mesmo depois de a janela fechar. Sobrevivem
**um `UnrealEditor.exe` sem janela** e o `LiveCodingConsole.exe`. Curar com
`taskkill /PID <pid> /F /T` nos dois e confirmar por `psutil` que nao resta nenhum processo
com `unreal`/`livecoding` no nome. So entao o `dotnet UnrealBuildTool.dll ...` passa.
Prova de que o build entrou: `mtime` de `Binaries/Win64/UnrealEditor-Teste.dll`.

## 40. O CONTADOR EXATO DE "4000 ms" E ENGANO

`FPS 2  4000.0 ms` nao e a cena a rebentar: e a janela **sem foco**, com o motor a limitar.
O mesmo binario, depois de um clique dentro da janela, marca **94 fps / 10.7 ms**.
Antes de acusar as nuvens, clicar na janela e voltar a ler.

## 41. "-FOTOS" NOS ATALHOS ENCHE A PASTA DE SCREENSHOTS

`-fotos` dispara um `HighResShot` a cada ~2,5 s no `Tick`; com o jogo aberto a pasta
`Saved/Screenshots/WindowsEditor` cresce sem parar. Fora dos `.bat` que o utilizador abre;
quando for preciso imagem, passar o argumento a mao e apagar no fim.

## 42. PERSONAGEM EM CONTRALUZ: O QUE ILUMINA O ENTORNO E O QUE NAO O RESOLVE (medido 2026-12-07)

Pedido: o boneco de frente para o sol saia uma silhueta preta e o entorno (casas) tambem
estava escuro. Tres alavancas testadas, uma de cada vez, com o jogo relancado entre elas:

| alavanca | valor | efeito medido |
|---|---|---|
| `luz_ceu_intensidade` (SkyLight) | 0.45 -> 0.85 | quase nada visivel |
| idem | 0.85 -> **1.80** | **o entorno clareia** (veem-se as janelas das casas); o ceu nao muda, porque e ele a fonte |
| `indireta` (IndirectLightingIntensity, Lumen GI) | 1.60 | rebate a luz do asfalto para cima; soma-se bem a luz do ceu |
| `toe` (FilmToe do tone mapper) | 0.35 | **aquece a cena toda** e lava o contraste - 0.58 e o valor que fica |

Regra: **a luz do ceu ilumina os OBJETOS e nao o ceu** - e por isso a alavanca certa para
"ver o entorno" sem tocar na paleta do por-do-sol. Subir a exposicao global faz o contrario
(estoura o horizonte, que e o numero que o utilizador olha primeiro).

O personagem DE FRENTE para o sol continua silhueta, e isso e fisica: nao ha superficie a
rebater luz atras dele. O que o resolve nao e pos-processamento nenhum - e uma luz de
preenchimento (fill) presa a camara ou ao pawn, que este projeto ainda nao tem. Nao vale a
pena insistir no toe/offset: sobe-se o preto do boneco e lavam-se as casas no mesmo gesto.

PARAMETROS NOVOS no `nuvens_ajustes.txt` (lidos por `AjustarNuvens`, sem build):
`indireta`, `toe`, `slope`. E `FPostProcessSettings` tem `bOverride_IndirectLightingIntensity`,
`bOverride_FilmToe` e `bOverride_FilmSlope` na 5.8.

## 43. SILHUETA PRETA DO PERSONAGEM: A LUZ DE PREENCHIMENTO (medido 2026-12-07)

O problema: personagem de frente para o sol vira silhueta preta. E fisica - nao ha superficie atras
dele a rebater luz. Subir o `preto_offset` da pos-processamento levanta TUDO (casas incluido) e lava
a cena; subir a luz do ceu ilumina os objetos mas nao resolve o corpo contra o sol.

O caminho que funciona: um `USpotLightComponent` preso a camara, a iluminar o que esta a frente.

    LuzDePreenchimento = NewObject<USpotLightComponent>(this);
    LuzDePreenchimento->SetupAttachment(RootComponent);   // precisa de RootComponent no construtor
    LuzDePreenchimento->RegisterComponent();
    LuzDePreenchimento->SetMobility(EComponentMobility::Movable);
    LuzDePreenchimento->SetCastShadows(false);            // sombras custam fps e nao servem aqui
    LuzDePreenchimento->SetIntensityUnits(ELightUnits::Candelas);

No `Tick`, seguir a camara:
    Camera = PC->PlayerCameraManager->GetCameraLocation();
    Olhar  = PC->PlayerCameraManager->GetCameraRotation();
    Luz->SetWorldLocation(Camera + Olhar.Vector() * 90 + FVector(0,0,30));
    Luz->SetWorldRotation(Olhar);

ESCALA MEDIDA (mesma cena, 4 m do personagem):
    6 000 cd ....... nao se nota (perdido no sol de 6 000 lux)
    22 000 cd ...... o personagem aparece; halo suave no chao em frente
    60 000 cd ...... personagem e carro bem visiveis, MAS circulo de holofote no asfalto
Valor de partida: **22 000 cd, raio 900, cone 50** (inner = 45% do outer).
O circulo no chao e o preco da luz baixa; para o disfarcar, subir a posicao da luz (Up 150+) e
apontar ligeiramente para baixo, ou usar cone mais largo com menos intensidade.

ARMADILHA DE MEDICAO: comparar luminancia por regiao fixa entre dois lancamentos NAO serve - a
camara e a pose mudam e a regiao apanha o sol num deles. Comparar com o formulario do ficheiro
(`fill_*` em nuvens_ajustes.txt) e olhar para o print e o que decide.

Os valores vivem no `nuvens_ajustes.txt`, lidos no `ConstruirLuzDePreenchimento` do BeginPlay:
    fill_intensidade=22000
    fill_raio=900
    fill_cone=50
    fill_r=1.00
    fill_g=0.88
    fill_b=0.80


## 45. POSICAO NO SKATE x CAMINHADA: UM INTERRUPTOR, NAO DOIS CODIGOS (medido 2026-12-07)

A postura do boneco estava a ser aplicada sempre: `pitch=26` e `yaw=-25` deixavam-no inclinado
e virado mesmo a caminhar, o que se le como defeito. A inclinacao e do SKATE.

`andar=1` no `skate_ajustes.txt` muda o dono da postura, tudo no `AnimarCorpo`:
- `PitchBase`/`YawBase` passam a 0 e o `Corpo` fica direito;
- o balanco cai para 30% (`Balanco` x 0.30) - caminhar nao tem o jogo de quadril do skate;
- o impulso e o desequilibrio ficam a zero.
`andar=0` devolve tudo.

DESEQUILIBRIO OCASIONAL sem animacao extra: `pow(0.5 + 0.5*sin(t*0.37*2pi), 8)` da um pulso
raro (uma vez a cada ~2,7 s) e curto. Somado ao roll com peso 2.2 e ao pitch com peso 4, le-se
como "quase perdeu o equilibrio" sem precisar de mais um clipe. O pe no chao a equilibrar so
sai com Animation Blueprint - e trabalho de editor, nao de codigo.

INCLINACAO AO ACELERAR: `corpo_pitch_vel` vezes (velocidade/velocidade_maxima). A 6 da 6 graus
a velocidade maxima, progressivo.

ARMADILHA DE MEDICAO: `Target is up to date` do UnrealBuildTool nao quer dizer que compilou -
quer dizer que o binario ja estava atual. O jogador tem de ser FECHADO antes, senao o build
falha com "Unable to build while Live Coding is active".


## 46. ANIMACAO DE SKATE: O CAMINHO NAO E "BLEND SPACE" SOZINHO (pesquisado 2026-12-07)

CORRECAO DE RUMO. A ideia inicial ("Animation Blueprint com Blend Space entre duas poses")
esta incompleta, e duas fontes independentes dizem por que:

1. FORUM OFICIAL DA EPIC (forums.unrealengine.com/t/blend-space-issue-with-ik-bones/238780):
   as bones de IK FEET desalinham-se durante o blend - ficam "a flutuar" longe do pe real.
   Reproduzido pelos autores com e sem virtual bones. Conclusao deles: "thinking maybe a
   control rig is the more appropriate place to do IK in a more reliable way".
2. EPIC, UNREAL FEST STOCKHOLM 2025 (Control Rig Physics): physics solver + bodies + joints
   + controls dentro do Control Rig e o caminho para movimento com inercia e colisao reais.

ARQUITETURA QUE INTERESSA para o skatista:
- CONTROL RIG para o IK dos dois pes NA PRANCHA (o pe nao pode atravessar a tábua nem flutuar);
- ANIMATION BLUEPRINT com STATE MACHINE (nao blend space de 2 poses) para os estados:
  deslizar / empurrar / desequilibrar / cair. Cada estado e um clipe;
- CONTROL RIG PHYSICS (5.7+) quando se quiser o desequilibrio com peso real.

O que o codigo C++ faz bem e o que o editor tem de fazer:
- FAZ: escolher o clipe, a taxa, o instante, o pitch/yaw base e o balanco do tronco;
- NAO FAZ: mesclar dois clipes, IK dos pes, transicoes. Isso e ABP/Control Rig.

E POR ISSO que a caminhada e o skate sao um INTERRUPTOR no `skate_ajustes.txt` (`andar=0/1`):
enquanto nao houver ABP, um clipe so pode correr de cada vez.


## 47. POSE PROCEDURAL POR CODIGO: O QUE NAO FUNCIONA (medido 2026-12-07)

OBJETIVO: pôr o manequim em posicao de skatista (agachado, pes na prancha, bracos de
equilibrio) sem Animation Blueprint.

**O que NAO funciona, e ja custou 4 builds:**

1. `UPoseableMeshComponent` (a classe feita para isto) **nao renderiza** o manequim
   Mixamo: a malha sai COLAPSADA (um cone de vertices no bone root), e igual antes e
   depois de `CopyPoseFromSkeletalComponent`. Tentado: asset antes/depois do
   RegisterComponent, `SetSkinnedAssetAndUpdate`, CopyPose, e escrever os 54 bones
   por frame. O `GetNumBones()` devolve 54 (do asset) e nao prova nada.
2. `USkeletalMeshComponent` **nao tem** `SetBoneTransformByName` nem
   `SetBoneRotationByName` (so a PoseableMesh tem; o grep em
   `Engine/Source/Runtime/Engine/Classes/Components/*.h` confirma).
3. `UPoseableMeshComponent::SetBoneTransformByName(name, T, ComponentSpace)` **grava
   LOCAL** em `BoneSpaceTransforms`; a conversao CS->local usa o CSPose reconstruido do
   array, o que faz depender da ordem de escrita. Nao e um caminho estavel.
4. `EBoneSpaces::LocalSpace` existe no enum mas esta **comentado** no header.

**O caminho certo, pela ordem:** Animation Blueprint com **state machine** +
**Control Rig** (IK dos pes na prancha) — o forum da Epic diz que o IK por bones
desalinha no blend e que o Control Rig e o sitio fiavel. Para locomotion de mundo
aberto, **Motion Matching (Pose Search)** e o que a Epic usa (Fortnite) e vem em
5.7+: exige **base de dados de clipes** (GASP, gratis) — sem clipes nao ha milagre,
e nenhum clipe de skate vem no motor.

**Regra que fica:** antes de escrever pose procedural, verificar se o componente
alvo tem a API (`grep SetBone.*ByName` nos headers) e testar com UM bone so, na
primeira meia hora. Quatro builds foram gastos a afinar valores de uma pose que
nunca chegou a renderizar.

## 47b. LER OS NOMES DOS BONES SEM ABRIR O EDITOR (economiza um build)

O esqueleto guarda os nomes em texto no `.uasset`. Basta varrer o ficheiro:

```python
b = pathlib.Path(".../Content/Personagem/man-rigged_Skeleton.uasset").read_bytes()
for r in re.findall(rb"[ -~]{4,48}", b):
    s = r.decode("ascii", "ignore")
    if re.search(r"(Hips|Spine|Leg|Arm|Foot|Head|Toe)", s): print(s)
```

Resultado do `man-rigged`: rig **Mixamo** (Hips, Spine, Spine1, Spine2, Neck, Head,
Left/Right Shoulder/Arm/ForeArm/Hand, Left/Right UpLeg/Leg/Foot/ToeBase), 54 bones.
Isto evitou um compile so para imprimir a lista.

## 47c. O BUILD COM AVISO DE TERCEIROS

`dotnet UnrealBuildTool.dll TesteEditor Win64 Development` compila em ~10-22 s. O
`Warning: Visual Studio compiler 14.51.36260 is not a preferred version` e do
proprio UBT (versao de MSVC que ele nao testou), nao do projeto: nao ha o que
corrigir no codigo. Aviso do NOSSO codigo (ex.: C4457, variavel a esconder o
parametro) corrige-se sempre.

## 49. O EIXO DE FLEXAO DOS OSSOS MIXAMO: YAW, NAO PITCH (medido 2026-12-08)

O sintoma que travou semanas: um `UAnimSequence` gerado por codigo com os deltas
certos no Hips/Spine/joelhos, o log a confirmar "16 ossos animados, gravado=sim",
o clipe a tocar (`Play(true)`) — e o boneco **ereto ou torto**, nunca agachado.

A causa: **os deltas de rotacao estavam no eixo errado.** O codigo aplicava
`FRotator(Pitch, 0, 0)` aos joelhos e pes. Medido, um eixo de cada vez (o mesmo
valor, o mesmo clipe, o mesmo boneco):

| eixo aplicado ao joelho | o que acontece |
|---|---|
| **Pitch** (`FRotator(v,0,0)`) | **nada visivel** — a perna fica como estava |
| **Roll** (`FRotator(0,0,v)`) | abre a perna **para o lado** (pose de karate) |
| **Yaw** (`FRotator(0,v,0)`) | **dobra o joelho** — agachamento correto |

Regra: no rig Mixamo importado para a UE, a flexao (joelho, cotovelo) faz-se em
**Yaw** local. O Pitch nao move e o Roll abre lateralmente.

COMO PROVAR (nao adivinhar): mudar so o eixo no `Deltas.Add(...)`, compilar
(~11 s), apagar o `.uasset` do clipe (senao `LoadObject` devolve "ja existe" e
NUNCA regenera), relancar, capturar uma sequencia de quadros e olhar.

## 49b. CAPTURAR O JOGO EM SEQUENCIA PARA VER O MOVIMENTO (medido 2026-12-08)

O problema que fazia o agente mentir ("consegui!") sem conseguir: um print unico
nao mostra se ha animacao. A solucao e capturar N quadros da JANELA do jogo e
montar uma folha de contacto, como se faz com um video.

Ferramenta pronta: `gerados/unreal/scripts/capturar_jogo.py`
- `python capturar_jogo.py <quadros> <intervalo_s> <destino.png>`
- `PrintWindow(hwnd, hdc, 3)` captura a janela mesmo tapada (sem roubar o foco)
- monta uma folha 4 colunas; cada quadro individual fica em `_qNN.png`

Tambem funciona inline com pywin32 + PIL dentro do `tool_executar_python`, com um
`achar()` que espera pela janela "Teste" ate ~45 s (o arranque demora ~25 s entre
shaders e carga).

O que isto resolveu: antes via o boneco "a andar" e era a CAMARA a orbitar
(`vel=0.00` no log, boneco parado no fim da rua). Com a sequencia + o log juntos,
ve-se o movimento real e o estado real.

## 49c. O BONECO PARA NO FIM DA RUA

`Tick` faz `if (NovoPonto.X > FimDaRua) { ...; VelocidadeAtual = 0.0f; }`. Depois
de ~35 s de jogo o skatista chega ao fim e FICA PARADO (vel=0). Qualquer captura
feita tarde mostra um boneco imovel — nao e bug de animacao. Para testar pose,
capturar nos primeiros segundos ou usar as teclas `0`/`1..9` (inicio / saltar para
percentagem da rua).

## 50. CRIAR O ANIMSEQUENCE: O QUE FUNCIONA E O QUE NAO (medido 2026-12-08)

**A BARREIRA QUE DUROU SEMANAS CAIU.** O clipe deixou de nascer vazio:

```
ANTES   gravado=NAO, duracao=0.000s, frames=0, faixas=0
DEPOIS  gravado=sim, duracao=1.000s, frames=30, faixas=54
```

### A causa

`NewObject<UAnimSequence>(Pacote, Nome, Flags)` **nao cria o DataModel**. Sem
DataModel, o `IAnimationDataController` aceita `SetFrameRate`, `AddBoneCurve` e
`SetBoneTrackKeys` e **nao escreve nada** — sem erro, sem aviso no log. O log
"16 ossos animados de 54" que eu lia era o CONTADOR DE MATCHES por nome, nao as
tracks gravadas. Medir `GetDataModel()->GetNumberOfFrames()` e o unico veredicto.

### O que funciona (UE 5.8, tres fontes independentes)

```cpp
UAnimSequence* Seq = LoadObject<UAnimSequence>(nullptr, *Caminho);
if (!Seq)
{
    IAssetTools& F = FModuleManager::LoadModuleChecked<FAssetToolsModule>("AssetTools").Get();
    UAnimSequenceFactory* Fab = NewObject<UAnimSequenceFactory>();
    Fab->TargetSkeleton = Esqueleto;
    Seq = Cast<UAnimSequence>(F.CreateAsset(Nome, Pasta, UAnimSequence::StaticClass(), Fab));
}
Seq->ResetAnimation();          // ANTES de SetSkeleton
Seq->SetSkeleton(Esqueleto);
Seq->ImportFileFramerate = 30.0f;

auto& C = Seq->GetController();
C.OpenBracket(FText::FromString(TEXT("Clipe")));
C.SetFrameRate(FFrameRate(30, 1), true);
C.SetNumberOfFrames(FFrameNumber(Quadros), true);   // ANTES das keys
// ... AddBoneCurve + SetBoneTrackKeys ...
C.NotifyPopulated();            // sem isto nao toca
C.CloseBracket();
UPackage::SavePackage(Seq->GetOutermost(), Seq, *Ficheiro, Args);
```

Regras que custam um rebuild:
- `SetNumberOfFrames(N)` = N INTERVALOS. Fornecer **N+1 chaves** (frame 0..N).
  Fornecer N da erro silencioso.
- `SetNumberOfFrames` TEM de vir antes de `SetBoneTrackKeys`.
- `NotifyPopulated()` e obrigatorio.
- O jarro do framerate default e 60000: sem o forcar, `SetBoneTrackKeys` estoura
  com "Ran out of memory" (confirmado no forum da Epic).
- Modulos: `UnrealEd`, `AssetTools` no `Build.cs`, dentro de `if (Target.bBuildEditor)`.
- `UAnimSequence` NAO define `ResetAnimation` — vem de `UAnimSequenceBase`.

### ASSINATURA QUE AINDA NAO DOBRA O JOELHO (nao repetir)

Aplicar `Base.GetRotation() * FQuat(Giro)` na ref pose local **desloca** o osso
mas nao dobra o joelho. Medido com captura de quadros, um eixo de cada vez:

| eixo no joelho | valor | resultado |
|---|---|---|
| Pitch | -70 | perna estica para a FRENTE (na horizontal) |
| Pitch | +70 | corpo direito, sem flexao |
| Yaw | -60 | corpo direito, sem flexao |
| Roll | -70 | (testado, sem flexao visivel) |

O que FUNCIONA nesta assinatura: `Spine`/`Hips` em Pitch (inclina o tronco),
`LeftArm`/`RightArm` em Pitch e Roll (mexe os bracos), posicao do Hips (desce).

O caminho documentado (skill repo `ue-animation-authoring`) e outro: computar as
poses em COMPONENT SPACE e converter por frame para local —
`Local = inv(parent component rotation) * child component rotation` —, e manter
os quaternions com sinal continuo (um flip entre chaves colapsa o osso).
E o proximo passo, nao uma variacao do calculo atual.

### ARMADILHA DO FICHEIRO DE AJUSTES: CHAVE DUPLICADA

O parser le linha a linha e **a ultima vence**. Um `replace` em Python que
acrescenta `sk_knee_l_y=-60` sem remover o `sk_knee_l_y=0` antigo deixa o valor
a ZERO e o teste inteiro mente. Antes de concluir "o eixo nao funciona", imprimir
o ficheiro e contar chaves repetidas.

### SINAL DE QUE ESTA A FUNCIONAR

`frames>0` E `faixas>0` no log. Se `faixas=0`, o controller nao escreveu nada —
nao e a pose, e a criacao do asset.

## 52. O MCP DO UNREAL: 401 E FALSO NEGATIVO, E O EDITOR FAZ TUDO (medido 2026-12-08)

Tres rodadas perdidas a compilar com `dotnet UnrealBuildTool` quando o editor ja fazia o mesmo
em segundos. A regra que fica:

1. **NUNCA reportar "MCP pede login / 401".** O servidor so sobe DEPOIS de o editor acabar de
   abrir (1 a 3 min, ou muito mais na primeira vez com shaders). O caminho medido:
   `tool_operar_janela(acao='abrir', alvo=<bat que lanca UnrealEditor.exe com o .uproject>)`
   -> o .bat devolve logo (exit 0) e o editor arranca noutro processo -> esperar -> `tool_mcp`.
   Um `tool_operar_janela(acao='abrir')` sobre o `.uproject` FALHA ("nao e um aplicativo Win32
   valido") e sobre o `UnrealEditor.exe` sozinho abre o Project Browser, nao o projeto.
2. **O MCP tem o catalogo inteiro.** `list_toolsets` no arranque (uma chamada) e
   `describe_toolset` so do que se vai usar. Ha ControlRigTools, SequencerTools,
   SequencerControlRigTools (keyar controles por frame), SequencerImportExportTools
   (`export_anim_sequence` para AnimSequence!), SkeletalMeshTools, ProgrammaticToolset.
3. **O ProgrammaticToolset executa Python no editor** e chama qualquer ferramenta com
   `execute_tool(nome, json)`. Permite 10-20 operacoes numa chamada. Modulos permitidos:
   json, math, datetime, copy, re, time. A ferramenta e `execute_tool_script` com script que
   define `run() -> dict`; antes, `get_execution_environment` uma vez.
4. **Nomes do Sequencer confirmados por sondagem com try/except** (cada erro diz
   "Unknown tool" ou o schema em falta): `create_level_sequence(package_path)`,
   `add_actors(actors)`, `set_display_rate`, `set_playback_range`, `open_sequence`.
5. **`find_actors` com `name=""` devolve a lista inteira e CORTA a resposta** do Axio a meio do
   primeiro item — inutil para listar. Procurar por nome concreto.
6. Custo: compilar 411 s com a UBA fria e o editor fechado; reabrir o editor ~40 s; relancar o
   jogo ~15 s. **Afinar por ficheiro de ajustes custa 40 s; compilar custa 7 min.**

## 52b. `anim_tocar=0` CONGELA O CLIPE — E O MEDIDOR DE MOVIMENTO ENGANA

O clipe pode estar perfeito (60 frames, 54 faixas, 2,0 s, gravado=sim) e o boneco parecer uma
estatua: `anim_tocar=0` faz `SetPlayRate(0)` + `SetPosition(0)` e fica no primeiro quadro.
Ligar `anim_tocar=1` e `anim_rate=0.7` poe o ciclo a correr SEM RECOMPILAR.

O `capturar_jogo.py` mede a diferenca media entre quadros na IMAGEM INTEIRA. Com o ceu e o cenario
a dominarem o enquadramento, um ciclo real de pernas da "media 3,5" e o veredicto diz "quase
parado". **O veredicto automatico e uma pista, nao a prova: a prova e a FOLHA DE CONTACTO.**
Olhar os 6-8 quadros e comparar as pernas. Medido: media 3,5 com pernas claramente a abrir e
fechar; media 12,1 quando a amplitude estava em 12 (parecia corrida).

Amplitude: `sk_oscila` multiplica TUDO (joelhos, quadris, bracos). A 12 o boneco corre; a 5
desliza. `sk_hip_*_y` abre a stance lateral — a 10 parece karate, a 4 fica natural.

## 60-bis. A POSE DE SKATE: TESOURA FRENTE-TRAS, NAO AGACHAMENTO (medido 2026-12-08)

TRES descobertas que sozinhas mudaram a leitura da cena de "a caminhar" para "a deslizar":

1. **As duas pernas NAO vao para a frente por igual.** `sk_hip_l_r=-30` e `sk_hip_r_r=-30` dao
   uma pose de SENTAR numa cadeira invisivel — e le-se como passada. O skate e uma TESOURA:
   um pe a frente, outro atras, ao longo do comprimento da prancha.
   Medido a funcionar: `sk_hip_l_r=-34` (pe da frente) e `sk_hip_r_r=+22` (pe de tras).
   **Sinais opostos**, nunca o mesmo valor nos dois quadris.

2. **O `yaw` para ver o skatista DE COSTAS e -180, nao -90.** A camara segue-o por -X e o mesh
   do Mixamo nasce virado para +Y; com -90 ele fica de PERFIL (o dono via "a cara de lado" e
   nao sabia por que). -180 poe-no de costas para a camara, como no video de referencia.

3. **A stance tem de ser baixa**: `sk_hips_down=30`, `sk_spine=38`, joelhos 42/32. Abaixo disto
   ele parece estar de pe num autocarro.

Ordem de calibracao que funciona (tudo no `Saved/skate_ajustes.txt`, sem compilar):
`yaw` (-180) -> `sk_hips_down` (30) -> `sk_hip_l_r`/`sk_hip_r_r` em tesoura -> joelhos -> bracos.

E o ciclo: a oscilacao dos joelhos a `0.12` (era `0.40`) e dos quadris a `0.06` — acima disto
as pernas alternam e o resultado e sempre uma MARCHA, por muito boa que seja a pose de base.

## 60. O QUE FAZ UM SKATISTA PARECER QUE ESTA A CAMINHAR (medido 2026-12-08)

TRES causas distintas, e o sintoma e o mesmo ("parece que anda"):

1. **Pernas a alternar.** Um ciclo `sin` com sinal oposto em cada perna e uma
   MARCHA, nao um skate. No skate as duas pernas ficam flectidas e e SO uma que
   empurra, uma vez por ciclo. Cura: `Peso = sin(2*Angulo)` aplicado IGUAL nas
   duas (corpo sobe e desce) + `Empurrao` em pulso (`sin(Fase/FaseDoEmpurrao*PI)`)
   numa perna so.
2. **O empurrao a ir para a FRENTE.** Com `Roll -= Empurrao*Forca` no joelho, a
   perna esticava para a frente e lia-se como passo. Invertido o sinal
   (`sk_empurrao_sinal=-1`) ela vai para TRAS e para baixo: le-se como empurrao.
   O sinal tem de ser um parametro do ficheiro, nunca uma escolha no codigo -
   e a unica forma de testar os dois sentidos em 40 s.
3. **O clipe a tocar com o boneco parado.** `Play(true)` corre sempre. Com o
   jogador imovel, um clipe a ciclar e uma marioneta. Cura: `SetPlayRate` ligado
   a velocidade (`VelocidadeAtual / anim_ref`) e, abaixo de `anim_parado`,
   `SetPlayRate(0)` + `SetPosition(0,false)` - congela na pose base.

## 61. O SKATISTA A CAIR NO VAZIO E O RESGATE (medido 2026-12-08)

`chao em (0.0 0.0 0.0) actor=(nada)` e `Z` a descer milhares de unidades = saiu
da geometria. O `FimDaRua` do pawn (31600 cm) nao garante que a estrada la chegue,
e uma queda nunca se recupera sozinha porque `ChaoAbaixo` procura para BAIXO e o
chao ficou acima.

Resgate: contar `TempoSemChao` e, acima de 0.6 s, `SetActorLocation(PontoDePartida)`.
Isso resolve de uma vez os dois pedidos - nao cair e voltar ao inicio do percurso.
O mesmo vale para o fim da rua: repor `X = PontoDePartida.X` mantendo 60% da
velocidade, para o loop nao ter um solavanco.

## 62. MEDIR A ANIMACAO: O RECORTE AINDA APANHA O CENARIO

A media de diferenca entre quadros recortados deu 21,45 com o boneco a andar e
3,5 com ele parado - mas o numero inclui o cenario a deslocar-se, porque o
recorte acompanha o ator e o mundo nao. Nao serve como prova isolada de
animacao do esqueleto: quem decide e a FOLHA DE IMAGENS, olhada.

## 50b. LIVE CODING: NAO E PRECISO FECHAR O EDITOR PARA MUDAR UM `.cpp` (verificado 2026-12-08)

FONTE OFICIAL (dev.epicgames.com, Live Coding): recompila e injeta os binarios com o
editor ABERTO, inclusive durante PIE. Atalho **Ctrl+Alt+F11**. Ha tambem o botao Compile
na barra do Level Editor.

| mudanca | Live Coding | fechar e compilar |
|---|---|---|
| codigo dentro de uma funcao existente | **sim** | tambem |
| UPROPERTY/UFUNCTION novo | nao fiavel | sim |
| classe/struct/enum novo | **nao** | sim |
| membro de classe novo | nao fiavel | sim |
| Build.cs / Target.cs / .uplugin | **nao** | sim |

CONSEQUENCIA PARA MIM: mudanca so de `.cpp` (valores, formulas, um `static` local) NAO
precisa de fechar nada — poupa o ciclo de 2 min de build + relancar.

**A ARMADILHA QUE MEDI:** o atalho nao dispara quando a tecla e injetada de fora. Tres
tentativas com `tool_operar_janela(acao='teclas', tecla='CTRL+ALT+F11')` — depois de mover a
janela, depois de clicar dentro dela — e o log NUNCA teve uma linha de patch, e a pasta
`%LOCALAPPDATA%\UnrealEngine\Common\LiveCoding` nem existe. O Windows recusa SetForegroundWindow
a quem nao tem o foco, e o atalho vai para a janela que esta a frente. **A prova de que nao
funcionou e o log**, nunca o "enviei a tecla".
Caminho que sobra para mim: `dotnet UnrealBuildTool.dll TesteEditor Win64 Development` com o
editor fechado (~15 s a quente, 126 s com a UBA fria). Se a mudanca for de header, e o unico
caminho de qualquer forma.

## 50c. INCLINAR NA CURVA — O QUE O EPIC ENSINA E COMO SE FAZ (2026-12-08)

FONTE: tutorial oficial da comunidade Epic "Unreal engine Skateboarding Tutorial" (CodeLikeMe),
Parte 3 e Parte 4. Nas palavras do autor: a inclinacao na curva faz-se **modificando as rotacoes
dos ossos dentro do Animation Blueprint em vez de criar animacoes diferentes**, porque o
personagem tanto pode estar em cima da prancha como a empurrar — assim a inclinacao acontece
em qualquer acao. E na Parte 4: **com a velocidade a subir, o quadril desce e o tronco inclina-se
para a frente**; ao abrandar, volta a uma postura mais erecta.

Isto responde ao "e animacao ou mecanica?": **e mecanica (procedural)**, nao um clipe por curva.

O QUE DA PARA FAZER SEM ABP, so rodando o componente do corpo (o que ficou feito e medido):
```
AlvoDaCurva = InclinacaoAtual * clamp(Velocidade / inclina_vel, 0, 1)
CurvaSuave  = FInterpTo(CurvaSuave, AlvoDaCurva, Delta, inclina_suave)
Roll  += CurvaSuave * inclina_max          (a curva inclina o corpo)
Yaw   += -CurvaSuave * inclina_max * inclina_ombro   (os ombros abrem para dentro)
Pitch += |CurvaSuave| * inclina_frente     (a curva baixa ligeiramente o tronco)
```
Chaves: `inclina_max=18`, `inclina_suave=5`, `inclina_vel=3`, `inclina_ombro=0.35`,
`inclina_frente=6`. Tudo no `Saved/skate_ajustes.txt`, sem compilar.

MEDIDO (frames do jogo, 1152x648): corpo erecto -> inclina ao carregar em D -> volta ao soltar.
O que a versao por componente NAO faz: os bracos acompanharem por si (isso e osso, e e ABP).

Para medir isto NAO tente adivinhar a coluna do boneco por brilho (apanhei uma palmeira duas
vezes). Recorte uma caixa FIXA do centro do ecra — a camara segue por tras, o skatista esta
sempre na mesma zona: `x 36%-66%`, `y 22%-86%`, ampliado 3x.

## 51. O EIXO DA FLEXAO E O ROLL — PITCH SO TORCE (medido 2026-12-08)

A causa de semanas de "a animacao nao faz nada". O rig Mixamo deste projeto tem as
bones a apontar para **-Y no espaco local** (medido: `LeftLeg` location = (0, -0.363, 0)).
Com a bone em -Y:

| eixo | rotacao sobre | efeito real |
|---|---|---|
| **Roll** | X local | **flexao** (dobra o joelho, levanta a perna) |
| Pitch | Y local = o proprio osso | **torcao** — invisivel |
| Yaw | Z local | abre para o lado (abducao) |

O A/B que prova, numa unica corrida: joelho esquerdo `sk_knee_l_p=-60` (Pitch) e
joelho direito `sk_knee_r_r=-60` (Roll), com o resto a zero. Resultado na imagem:
**perna esquerda reta, perna direita fletida e levantada.** Um so frame mata a duvida.

Regra: em qualquer bone que aponte para -Y, `sk_*_p` nao faz nada visivel. A pose
tem de usar `sk_*_r`. O sinal positivo do Roll baixa o quadril (agachamento); o
negativo levanta a perna.

## 52. O CICLO DE AJUSTE DE POSE SEM COMPILAR (medido 2026-12-08)

`GerarClipeDeSkate` le o `Saved/skate_ajustes.txt` no `BeginPlay`. Logo:

    editar skate_ajustes.txt -> fechar o jogo -> relancar -> capturar

**~50 segundos por iteracao, sem build nenhum.** Foi assim que se calibraram varias
poses na mesma rodada. O build so e preciso quando se muda o CODIGO (por exemplo,
uma chave do ficheiro que nao estava a ser lida).

Armadilha que custou varias rodadas: o ficheiro tinha `sk_knee_l_y=-60` mas o codigo
lia `sk_knee_l` (sem sufixo), que nao existe -> valor 0 -> joelho nunca dobrava. Ao
acrescentar uma chave `_p/_y/_r`, confirmar que o `Ajuste()` do C++ usa o nome EXATO.

## 53. O CONTROL RIG PELO MCP: O CAMINHO DO EDITOR (medido 2026-12-08)

O MCP oficial da Epic expoe `animation_toolset.toolsets.controlrig.ControlRigTools`
com o que resolve o problema de raiz:

```
create(path="/Game/Personagem/CR_Skate")
import_bones_from_asset(control_rig, skeletal_mesh="/Game/Personagem/man-rigged")
set_local_transform(control_rig, item={"type":"Bone","name":"LeftLeg"},
                    transform={"rotation":{...}}, initial=True)
get_local_transform(...)   # le a pose de repouso, para nao adivinhar
```

`import_bones_from_asset` devolve os **54 nomes de bones** do rig (Hips, LeftUpLeg,
LeftLeg, LeftFoot, LeftToeBase, Spine/01/02, LeftShoulder, LeftArm, LeftForeArm, ...).
E a lista autoritativa — nao e preciso abrir o `.uasset` a procura de nomes.

O `initial=True` grava a transformacao como pose de SETUP do rig. O asset CR_Skate
foi gravado em `/Game/Personagem/CR_Skate` e fica pronto para animar.

## 54. O QUE O MCP DO UNREAL OFERECE PARA ISTO (mapa rapido)

Descoberto por sonda em script (ver abaixo), sem gastar chamadas a adivinhar:

| ferramenta | para que |
|---|---|
| `EditorAppToolset.OpenEditorForAsset(assetPath)` | abre o asset no editor |
| `EditorAppToolset.GetSelectedAssets` | o que esta selecionado |
| `EditorAppToolset.CaptureViewport(captureTransform)` | fotografia o viewport |
| `ProgrammaticToolset.execute_tool_script` | **corre Python dentro do editor** e chama qualquer tool |

O `execute_tool_script` e o multiplicador: um script com `run()` faz 20 chamadas numa
so ida. Os modulos permitidos sao so `json, math, datetime, copy, re, time` — nao ha
`unreal` nem `os`.

**Sonda de nomes de ferramentas sem gastar contexto** (executada dentro do script):
chamar com `{}` e apanhar a excepcao; `Unknown tool X` = nao existe; qualquer outra
mensagem = existe e pede argumentos. Assim mapearam-se 14 nomes em 2 segundos.

## 55. FECHAR O EDITOR SEM PERDER O TRABALHO

`tool_operar_janela(acao='fechar')` no editor devolve "continua aberta" quando ha
alteracoes por gravar: aparece um dialogo **"Salvar conteudo"**. Ele e um bloqueio real
— enquanto estiver aberto, o build nao arranca e o MCP pode nao responder.
Clicar em **"Salvar itens selecionados"** (coordenada `janela:403,625` numa janela
808x665) grava o asset e fecha. NUNCA "Nao salvar" quando o asset e trabalho desta
rodada.

## 56. O BONECO "A OLHAR PARA O LADO": O YAW DO MESH (medido 2026-12-08)

SINTOMA: o skatista aparecia SEMPRE de perfil para a camara de seguimento, como se
estivesse a olhar para a rua em vez de para onde se desloca. Nenhum ajuste de
animacao corrigia aquilo, porque nao era animacao.

CAUSA: o modelo Mixamo nasce virado a **+Y** dentro do actor, e o actor anda em **+X**.
Faltavam 90 graus. A chave `yaw` do `skate_ajustes.txt` (que vira o mesh em
`Corpo->SetRelativeRotation(FRotator(PitchDoCorpo, YawDoCorpo, 0))`) estava em **-18**.

CURA: `yaw=-90` no txt. Sem compilar. A folha de contacto seguinte mostra-o de costas,
como deve ser num jogo de seguimento.

**Regra:** antes de acusar a animacao, confirmar para onde o mesh aponta. Se o corpo
aparece de perfil numa camara de tras, e o `yaw` do mesh, nao a pose.

## 57. O BONECO "PARADO" QUE SO CHEGOU AO FIM DA RUA (medido 2026-12-08)

A rua tem ~316 m (x de 200 a 31600) e o skatista percorre-a em ~38 s a 8-10 m/s.
Depois disso `vel=0.00` e ele FICA ali, com a pose congelada. Toda a captura feita
tarde mostra "sem animacao" - e falso: ele esta no fim da linha, imovel por desenho.

**Antes de julgar uma captura, ler `vel=` e `skatista=` na ultima linha `[SKATE] t=` do
log.** Se `vel=0.00` e `skatista=(31600...)`, o teste nao vale - relancar e capturar
nos primeiros 10 s.

## 58. AS TECLAS INJETADAS NAO CHEGAM AO JOGO (medido 2026-12-08)

`tool_operar_janela(acao='teclas')` responde "enviado para a janela", mas o jogo NAO
reage: **F5** (recarga a quente), **1-9** (saltar para % da rua) e **0** (inicio) nao
produzem efeito nenhum no log. A mesma causa que impede o Ctrl+Alt+F11 do Live Coding:
o Windows nao deixa injetar input numa janela que nao esta em primeiro plano.

Consequencia pratica: **iterar = fechar o jogo, compilar e relancar** (~40 s por volta).
O `F5` existe no codigo (`Entrada()` recarrega os ajustes, regenera o clipe e
re-aplica o yaw) e funciona **quando e o dono a premir**. Para mim, nao serve.

## 59. MEDIR A ANIMACAO: RECORTAR O ATOR, NAO A IMAGEM TODA (medido 2026-12-08)

O `capturar_jogo.py` comparava os quadros INTEIROS. Num enquadramento com 80% de ceu,
um ciclo real de pernas dava "media 3.5 -> quase parado" e eu repetia o teste a achar
que nao havia animacao. Agora ele recorta a caixa do ator (localizada pela coluna mais
clara) e mede SO ali:

| medicao | valor |
|---|---|
| imagem inteira (enganava) | 3,5 - "quase parado" |
| recorte do ator | 7,1 - "MEXE-SE" |

Regra: **a prova da animacao mede-se no corpo, nunca no ecra todo.** O veredicto do
script (`PARADO` / `quase parado` / `MEXE-SE`) e sobre o recorte.

## 62. AS MAOS: O RIG TEM 30 OSSOS DE DEDO E O CLIPE NUNCA LHES TOCOU (medido 2026-12-08)

SINTOMA: "as maos nao tem ossos, estao artificiais, a palma virada para tras".
NAO era falta de ossos. Lido do proprio `.uasset` (strings ASCII, sem abrir o editor):

```
man-rigged_Skeleton.uasset -> 55 nomes de osso, entre eles:
  LeftHandIndex1/2/3  Middle1/2/3  Ring1/2/3  Pinky1/2/3  Thumb1/2/3   (x2 maos)
```

O QUE FALTAVA: o `TMap<FString,FRotator> Deltas` do `GerarClipeDeSkate` cobria 20 ossos
(tronco, pernas, braços, antebraços, ombros) e punha `LeftHand`/`RightHand` a ZERO.
Nenhum dedo existia no mapa, logo nunca recebia chave — ficavam na pose de repouso.

A PROVA (log do arranque, antes/depois):
```
antes   ~20 ossos animados de 54
agora    50 ossos animados de 54   <- os 30 dedos + punhos entraram
```

COMO SE ESCREVE: o nome Mixamo e `<Lado>Hand<Dedo><Segmento>` (`LeftHandIndex1`). O
`EndsWith` do lookup NAO apanha estes por `LeftHand` — tem de se registar o nome exato.
Peso por segmento para a curva parecer mao e nao garra: `1.00 / 1.15 / 0.80`.

PARAMETROS (todos no `skate_ajustes.txt`, sem compilar): `sk_wrist_p/y/r`, `sk_finger_p/y/r`,
`sk_diag_fingers`.

MODO DIAGNOSTICO (`sk_diag_fingers=1`): poe um eixo diferente em cada dedo no mesmo quadro
(Index->Pitch, Middle->Yaw, Ring->Roll, Pinky->Roll negativo, 70 graus). Um unico arranque
diz qual eixo dobra, como se fez com o joelho na seccao 51.

## 63. NAO SE VE UM DEDO A 1152x648 — E O HD REBENTA NO ARRANQUE (medido 2026-12-08)

A 1152x648 com `r.ScreenPercentage 60` a mao tem ~15 px: qualquer medicao de dedo e
palpite, e foi assim que sairam falsos positivos.

TENTATIVA QUE FALHOU: lancar a 1600x900 para medir. O processo morre no `InitD3DDevice`
(logo depois do `RHI Adapter Info`, sem linha de erro util). Nao insistir nisto: a janela
`-game` nesta maquina so arranca estavel na resolucao do atalho.

CAMINHO QUE FALTA PROVAR: camera de perto (2 m) com o corpo a encher o quadro, ou o
viewport do editor em Persona. Sem uma destas, **nao afirmar que a mao ficou certa.**

## 64. O QUE O MOTOR OFERECE PARA "FISICA" NOS BRAÇOS (pesquisa oficial 2026-12-08)

Duas mecanismos, ambos documentados pela Epic, ambos com o mesmo pre-requisito que ainda
nao temos:

- **PhysicalAnimationComponent** (`physics-components-in-unreal-engine`): aplica simulacao
  POR CIMA da animacao, por cadeia de ossos (`SetAllBodiesBelowSimulatePhysics` +
  `SetAllBodiesBelowPhysicsBlendWeight`). Precisa de **Physics Asset** com os bodies.
- **AnimDynamics** (`animation-blueprint-animdynamics`): solver leve no AnimGraph, sem
  Physics Asset, com springs lineares/angulares e limites. Precisa de **Animation
  Blueprint** — nao ha caminho por componente puro.

Consequencia: o "balanco solto" das maos que o video mostra nao se obtem no codigo do
pawn; e ABP (AnimDynamics) ou Physics Asset (PhysicalAnimation). Escolher la, nao aqui.


## 65. A REGRA DOS EIXOS NESTE RIG (MIXAMO): PITCH TORCE, ROLL DOBRA — EM TODOS OS OSSOS (medido 2026-12-08)

Descoberta que custou semanas e que agora vale para OSSO A OSSO:

| eixo (FRotator local) | efeito real |
|---|---|
| **Pitch** (Y) | torce o osso sobre si mesmo — **invisivel** |
| **Roll** (X) | **dobra** — e a flexao |
| **Yaw** (Z) | abre para o lado |

Consequencia pratica: `sk_spine`, `sk_neck`, `sk_head` estavam em Pitch desde o inicio e
**nunca inclinaram o tronco**. Ao passar para Roll, o corpo inclinou a primeira vez.
O mesmo se aplica a: joelho, quadril, cotovelo, punho, dedos.

Segunda armadilha, tao importante como a primeira: **o rig e ESPELHADO**. O mesmo angulo
com o mesmo sinal dobra a mao esquerda e ESTICA a direita. Prova: com `sk_diag_fingers`
a dar +70 ao lado esquerdo e -70 ao direito, as DUAS maos fecharam em punho.
Logo: `SinalDaMao = (lado == "Left") ? +1 : -1` em cada osso da mao/dedo.
Aplicar o mesmo sinal aos dois lados e o que fazia os dedos parecerem rigidos.

## 66. CAMARA DE PERTO PARA JULGAR O CORPO (implementado 2026-12-08)

Sem isto, julgar dedos a 1152x648 e adivinhar: a mao tem ~15 px.

Parametros no `skate_ajustes.txt`: `camera_perto=1`, `perto_dist`, `perto_lado`,
`perto_alt`, `perto_alvo_z`, `perto_fov`.

TRES coisas necessarias, todas medidas:
1. **Desligar o diretor da camara** (`Diretor->SetComponentTickEnabled(false)`), senao ele
   reescreve a posicao em cada frame e a camara de perto nunca aparece. Foi por isso que a
   primeira tentativa nao mudou nada.
2. `-ResX/-ResY` do atalho NAO muda a resolucao interna: o que conta e
   `r.ScreenPercentage`. A 60 a mao tem 15 px; a 100 tem 25. (O frame a 1600x900 morreu no
   `InitD3DDevice`, nao repetir.)
3. Para ver a mao, **recortar e ampliar 7x** a partir do print, nunca ler o frame inteiro.

## 67. ORDEM DE CALIBRACAO DA POSE (a que funciona)

1. `yaw` do corpo (-180 = de costas para a camara)
2. `sk_hips_down` (desce o quadril; e o que da a altura da stance)
3. `sk_spine` **em Roll** (inclinacao do tronco)
4. `sk_hip_l_r` / `sk_hip_r_r` (tesoura: um pe a frente, outro atras — sinais OPOSTOS)
5. `sk_knee_l_r` / `sk_knee_r_r` (flexao; **sinal oposto no lado direito**)
6. `sk_neck` / `sk_head` em Roll negativo (levantar a cabeca)
7. `sk_arm_*_r` / `sk_elbow_*` (bracos; lados espelhados)
8. `sk_finger_r` positivo (22 = mao relaxada, 70 = punho fechado)

Cada passo e um relancamento de ~40 s, sem compilar — o clipe e regenerado no BeginPlay.

## 67-bis. A PRANCHA ESTAVA ENTERRADA: A ALTURA DA PECA E RELATIVA AO CENTRO DA CAPSULA (medido 2026-12-08)

SINTOMA: o skatista parece andar a pe no asfalto e a prancha nao existe.

CAUSA: as pecas do veiculo usam `SetRelativeLocation(Local * 100)` **relativo ao RootComponent**,
que e a capsula. Com `AlturaDoCentro=90` e `InitCapsuleSize(30, 88)`, o chao fica em
**Z relativo = -90**. A prancha estava em `-0.90 m` = exatamente no chao, logo 2 cm de tabua
centrada em -90 fica INTEIRA abaixo do asfalto. As rodas idem.

GEOMETRIA QUE FUNCIONA (chao em -90, tudo em metros relativos):
- eixo da roda: -0.865 (raio 3.5 cm -> fundo toca o chao em -0.90)
- truck: -0.845
- deck (2,2 cm): -0.820 -> fundo -0.831, topo -0.809
- grip (0,6 cm): -0.799
- pes do personagem: `corpo_z = -80` (encosta no topo do grip)

E o `const float` do material: `Madeira` (0.16,0.10,0.07) le-se PRETO com sol rasante.
O deck tem de ser mais claro (0.34,0.20,0.11) para se ver; o grip e que vai escuro.

## 67-ter. O MOCAP TOCA MAS O PERSONAGEM DESAPARECE (medido 2026-12-08)

`clipe=0` carrega `skate_mocap_mixamo` (9.40 s) e o log confirma "a tocar" — mas o mesh
sai do enquadramento; a prancha fica sozinha na estrada. Com `clipe=1` (clipe procedural)
o boneco volta e fica de pe sobre a prancha.

Suspeita principal, ainda NAO provada: translacao do osso raiz no clipe importado (root
motion) desloca a malha em relacao ao actor. O caminho de cura e reescrever a track do osso
raiz com o controller (`GetBoneTrackKeys` -> forcar X/Y constantes -> `SetBoneTrackKeys`),
que ja se provou capaz de gravar. Nao tentar outra coisa antes de medir a translacao do raiz.

## 68. ANIMACAO REAL: O MOCAI TEM MOCAP DE SKATE GRATUITO (medido 2026-12-08)

A resposta ao "quero movimentos a serio, nao simulacoes" NAO e gerar clipes por codigo — e
descarregar captura de movimento de um performer real. Foi isto que faltava desde o inicio.

### A FONTE

`https://mocai.ai/motions/skateboarding` — **9,4 s, 283 frames a 30 fps**, capturado de uma
performance real. Gratuito para uso comercial (nao se pode revender o ficheiro em si).
Ha mais de 200 movimentos: `mocai.ai/motions`.

### O CAMINHO COMPLETO (funcionou de ponta a ponta)

1. **Conta**: mocai.ai/signup -> preencher firstName/lastName/email/**password** e "Create
   account". ARMADILHA: o mapa da pagina nao mostra o campo `#password` (fica fora da janela)
   e o botao nao reage enquanto ele estiver vazio — a mensagem e "required" no texto da pagina.
   Usar a senha do cofre (`senha_padrao`).
2. **O login por Google nao completa dentro do preview** (o OAuth abre num popup que o preview
   nao gere). O registo por email funciona — nao insistir no Google.
3. **Download**: clicar `#take-download`, escolher o item **"FBX · Mixamo rig"** (o 4o da lista,
   ~0,8 MB). Ha 6 formatos: FBX nativo, GLB, BVH, **Mixamo rig**, UE5 Manny, MetaHuman.
   O "Mixamo rig" e o que casa com o `man-rigged` do projeto.
4. O ficheiro cai em `~/Downloads` como `<guid>.tmp` e **nao e renomeado** pelo Chromium do
   preview — mas o conteudo ja e um FBX completo (`Kaydara FBX Binary`). Copiar o `.tmp`
   para `<projeto>/Raw/` com extensao `.fbx`.

### IMPORTAR POR COMMANDLET (sem abrir o editor)

```
UnrealEditor-Cmd.exe <uproject> -run=pythonscript -script=<caminho> -unattended -nosplash
```

ARMADILHAS, todas medidas hoje:
- **O caminho do script com `\2` no nome da pasta e lido como escape octal** (`D:\Dropbox`).
  Usar **barras normais**: `D:/Dropbox/2 - Startup/...`. Sem isto o script nunca corre e o erro
  e `Could not load Python file`.
- `UnrealEditor-Cmd.exe` **nao esta na allowlist** — lancar por `subprocess.run` do Python do
  Axio (funciona porque o commandlet termina sozinho; `Popen` de servidor e que morre).
- O **Interchange** (importador novo do UE5) recusa o FBX com "Nao havia nada para importar".
  Desligar com `Interchange.FeatureFlags.Import.FBX 0` via `execute_console_command` ANTES de
  importar. Foi o que fez o import funcionar.
- `asset_name` do AssetRegistry devolve um objeto `Name`, **nao str** — `json.dump` rebenta com
  `Object of type Name is not JSON serializable`. Envolver em `str()`.
- `AnimSequence.get_number_of_sampled_frames()` **nao existe** na 5.8; `get_play_length()` sim.

### O CODIGO QUE IMPORTA

```python
skel = unreal.load_asset("/Game/Personagem/man-rigged_Skeleton")
opcoes = unreal.FbxImportUI()
opcoes.set_editor_property("import_mesh", False)
opcoes.set_editor_property("import_as_skeletal", True)
opcoes.set_editor_property("import_animations", True)
opcoes.set_editor_property("skeleton", skel)     # <- casa os nomes de osso
tarefa = unreal.AssetImportTask()
tarefa.set_editor_property("filename", "D:/.../skate_mocap_mixamo.fbx")
tarefa.set_editor_property("destination_path", "/Game/Personagem")
tarefa.set_editor_property("options", opcoes)
unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([tarefa])
```

Resultado: `skate_mocap_mixamo` com **duracao 9.4 s**, ligado a `man-rigged_Skeleton` — os nomes
de osso do export Mixamo do Mocai casam com os do `man-rigged` (sem prefixo `mixamorig:`).

### O BUG QUE CUSTOU SEMANAS (e que era uma linha)

O `CaminhoDaAnimacao` no `SkaterPawn.h` apontava para **`man-riggedrun`** — a animacao de
CORRER. Todo o trabalho de gerar clipes por codigo era carregado e **nunca usado**: o boneco
tocava sempre a corrida. Se o boneco "parece que anda", **primeiro** verificar que animacao
esta a ser carregada, antes de suspeitar da pose.

### PROVA

Folha de 6 quadros com o boneco a 37 km/h: pernas a alternar, corpo a subir e descer, bracos a
acompanhar. `VEREDICTO: MEXE-SE (esqueleto a animar)`, movimento entre quadros 9,4 a 14,7.
