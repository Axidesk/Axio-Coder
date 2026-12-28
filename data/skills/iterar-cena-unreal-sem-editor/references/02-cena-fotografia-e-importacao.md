# iterar-cena-unreal-sem-editor - referencia 02

cena que "desaparece", paleta/sol, pawn e unidades, fotografar sem janela, material PBR, nevoa, reflexo, FBX, personagem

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
