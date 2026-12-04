---
name: iterar-cena-unreal-sem-editor
description: "Itera uma cena em Unreal C++ sem abrir o editor: corre em -game, le a janela, prova por numeros. Usar quando for preciso construir/afinar cena, camara ou movimento num projeto UE e o editor demora minutos a abrir."
author: Axio Coder
---

MEDIDO A 2026-12-04 num projeto UE 5.8 (skate cinematografico, GTX 1660 Ti 6 GB).
O editor levava minutos e travava no splash; o jogo abria em 20 s.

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
