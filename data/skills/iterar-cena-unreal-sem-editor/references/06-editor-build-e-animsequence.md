# iterar-cena-unreal-sem-editor - referencia 06

editor aberto bloqueia build, contraluz e silhueta, skate x caminhada, AnimSequence, ler nomes de bones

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
