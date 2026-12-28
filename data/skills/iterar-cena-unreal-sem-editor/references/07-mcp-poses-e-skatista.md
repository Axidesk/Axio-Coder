# iterar-cena-unreal-sem-editor - referencia 07

MCP do Unreal, live coding, poses (tesoura, eixos, roll), medir animacao, control rig, teclas injetadas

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
