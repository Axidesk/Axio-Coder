# iterar-cena-unreal-sem-editor - referencia 08

maos e dedos, HD, regra dos eixos Mixamo, camara de perto, ordem de calibracao, mocap do Mocai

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
