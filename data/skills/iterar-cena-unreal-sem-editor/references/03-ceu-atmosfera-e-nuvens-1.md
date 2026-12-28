# iterar-cena-unreal-sem-editor - referencia 03

ceu: as causas reais, igualar referencia, pitch do sol, nuvens em 6 GB, domo, SM_SkySphere, numeros de referencia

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
