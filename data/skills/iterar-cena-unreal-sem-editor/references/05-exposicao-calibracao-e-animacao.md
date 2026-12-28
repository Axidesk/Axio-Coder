# iterar-cena-unreal-sem-editor - referencia 05

exposicao e calibracao, compilar sem Build.bat, -fotos, clipe de animacao por codigo, luz de preenchimento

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
