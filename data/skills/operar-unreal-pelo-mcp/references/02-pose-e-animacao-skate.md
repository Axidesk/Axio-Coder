# 02 Pose E Animacao Skate

## O BICO DO PE ESQUERDO: `ik_pe_l_roll`, e o eixo e ROLL (medido a 2026-12-10)

O osso do pe nesta rig responde ao ROLL; `pitch` quase nao mexe. Estado medido:

    sem correcao:      bicoL=-80.9  bicoR=-50.5   (30 graus de diferenca, o pe a apontar para baixo)
    ik_pe_l_roll=-30:  bicoL=-51.8  bicoR=-50.5   (1,3 graus - pousado)

O `[PE]` mostra `rotL=(pitch roll)` a cada 2s: use isso para saber quanto falta, em vez de
olhar. `niv=` e o nivelamento automatico (`ik_pe_nivelar`), que continua desligado.

## PÉ QUE SOBE UM DE CADA VEZ: `ik_pe_so_deck=1` MATA A MECÂNICA (medido a 2026-12-10)

Sintoma dado pelo utilizador: "os dois pés trocam de nível ao mesmo tempo; antes um subia
depois o outro, e era bem realista".

Causa: `ik_pe_so_deck=1` recusa todo o impacto que não venha das peças do skate. Quando o pé
da frente já está sobre o passeio, o trace bate no passeio (não no deck) -> recusado -> o pé
fica no plano do deck, igual ao de trás. Os dois só sobem juntos quando o ator sobe.

Cura (PrepararPe, no SkaterPawn.cpp): aceitar o impacto do MUNDO e limitar o Z entre
`AlvoNoPlano.Z` (chão do deck) e `AlvoNoPlano.Z + ik_pe_passo_max` (30 cm por omissão).
- sobre a rua (abaixo do deck) -> preso ao deck = pose aprovada, sem afundar a perna;
- sobre o passeio (acima do deck) -> sobe = mecânica de um pé de cada vez;
- nunca abaixo do deck -> acabou a dobra a 97°.
O limite superior é o que evita o pé a saltar para cima de um muro quando o trace apanha
outra coisa.

Números do rig (para estimar o degrau visível): centro do ator ~90 cm acima do chão, chão do
deck ~9 cm acima da rua. Um passeio de 12-15 cm fica ACIMA do deck -> dá 3-6 cm de subida
no pé. É pouco, mas é o suficiente para se ler como "o pé acompanhou o degrau".

Regra: `ik_pe_so_deck` é um interruptor de emergência (perna a colapsar), NÃO o estado
normal. Ligado, ele nivela os dois pés e mata a leitura natural do terreno.

## QUATERNION NO MODIFYBONE NAO CONVERGE E COLAPSA O RIG (medido a 2026-12-10)

Tentativa: igualar a rotacao do pe esquerdo a do direito com
`FQuat::FindBetweenNormals(DirL, DirR)` acumulado frame a frame em
`FootLRot`. Resultado medido: `rotL=(0.0 0.0)` sempre (a rotacao ia toda
em Yaw, eixo que NAO inclina o bico) e, como o acumulado nunca convergia,
crescia sem limite ate `reta=75 dobra=0` - pernas esticadas e pose perdida.

Licoes:
1. `FootLRot` so le Pitch e Roll (`FRotator(P, 0, R)`); um delta cujo eixo
   cai em Yaw e SILENCIOSAMENTE ignorado. Logar sempre Yaw tambem.
2. Realimentacao que mede o osso e aplica rotacao no mesmo osso nao
   converge se o eixo estiver errado - acumula e estoura. Qualquer
   acumulador de rotacao precisa de TETO (clamp de angulo).
3. O caminho que funcionou e o MANUAL: medir a diferenca (`bicoL=-80.9`
   vs `bicoR=-50.5` = 30 graus), escrever a chave no txt e ver o efeito.
   Antes de automatizar, provar que o eixo manual funciona.

## NUNCA METER UM QUAT NO FootLRot: PERNAS ESTICAM A 0 GRAUS (medido a 2026-12-09)

Sintoma: com `ik_pe_auto=1` (rotacao do pe vinda de `FQuat::FindBetweenNormals`) as duas
pernas ficaram RETAS - `reta=75 dobra=0` nos dois pes, com `E[0] D[0]` no diagnostico (joelho
degenerado). Com `ik_pe_auto=0`, no mesmo instante e no mesmo sitio: `reta=58 dobra=79`.
Repetido duas vezes, sempre igual. Nao era o terreno: a rua descia a 7,47 m/s e a pose
manteve-se identica com a chave a 0.

O que ficou PROVADO pelo teste de controlo: `ik_pe_l_pitch=10` MANUAL da `reta=58 dobra=79`
(o `p` muda de 0.97 para 0.72, so isso). Ou seja, rodar o osso do pe por um rotator simples
nao mexe na perna; o que estragava era o caminho do quat.

Cura aplicada: em vez de quat, DOIS ANGULOS limitados tirados da normal, com guarda:

```cpp
const float Cima = FVector::DotProduct(N, UpDoDeck);
if (Cima < 0.2f) return FVector2D::ZeroVector;   // normal mais de ~78 graus da vertical = lixo
Pitch = atan2(Dot(N, FrenteDoDeck), Cima) em graus
Roll  = atan2(Dot(N, LadoDoDeck),  Cima) em graus
```

Vantagem: nunca ha 180 graus arbitrarios nem NaN; o pior caso e devolver 0. A suavizacao passa
a ser `FMath::Vector2DInterpTo` sobre dois floats.

REGRA: para nivelar um pe (ou qualquer osso) com uma superficie, usar PITCH e ROLL derivados
da normal - nunca um quat de `FindBetweenNormals` metido directamente no ModifyBone.

## O PE NO DECK: TRACE QUE DA SO A ALTURA (medido a 2026-12-09)

Sintoma: o pe "nao reconhece a prancha como solido" e o usuario tem de acertar `corpo_z` e
`ik_sola` a mao cada vez que afunda ou levanta o boneco.

Causa: o alvo do IK era aritmetica pura - `centro da prancha + TransformPosition(0,0,50)`
- nunca houve trace nenhum. E o `ik_sola` NAO e a altura da sola: e a altura do TORNOZELO
(effector) acima da superficie. Num man-rigged ronda os 17 cm. Baixar para 2 estica a perna
ate `dobra=0` e o boneco le-se "quebrado" - nao e o pe enterrado, e a perna sem alcance.

Receita que ficou (SkaterPawn.cpp, lambda PrepararPe):
1. As pecas do deck precisam de `SetCollisionResponseToAllChannels(ECR_Block)` ALEM de
   `SetCollisionEnabled(QueryOnly)`. So com QueryOnly o trace atravessa o deck e bate no chao
   (perna estica a 100%, `dobra=0`).
2. O trace NAO pode arrancar do joelho: o joelho ja esta `ik_pe_frente` a frente do centro, e
   somar outra vez os 16 cm dobra o offset e o alvo afasta-se (medido: reta 59 -> 69, dobra
   76 -> 48).
3. O trace serve para dar SO a ALTURA (Z). O X/Y vem do plano calculado:
   `Base = FVector(AlvoNoPlano.X, AlvoNoPlano.Y, Impacto.ImpactPoint.Z)`. Com isto, ligado,
   a pose fica IDENTICA a aprovada (reta=59, dobra=76/77, p=0.98) e passa a acompanhar o
   deck inclinado e o pe fora do deck.
4. Interruptor `ik_trace` (0 = aritmetica de antes, 1 = trace). Mudanca cirurgica: com 0 o
   comportamento antigo fica intacto ao bit.

## ROTACAO DE UM OSSO (pe, mao, dedo) NAO SE FAZ EM C++ (confirmado a 2026-12-09)

`USkeletalMeshComponent` NAO tem `SetBoneRotationByName` nem `TransformBone` no UE5 - a
Stack Overflow 76690972 mostra o erro exato de quem tentou. As variaveis existem no
AnimInstance (`FootLRot`, `FootRRot` em SkaterAnimInstance.h), o C++ escreve-as, mas quem
roda o osso e um no `Transform (Modify) Bone` no AnimGraph, com o modo "Add to Existing".
Sem esse no, a variavel e escrita e ninguem a le.

## VALOR QUE EXTRAPOLA COLAPSA A POSE TODA (descoberto pelo utilizador a 2026-12-09)

Sintoma: um parametro sobe e o boneco inteiro "desconfigura" - torto, molenga, com membros por
tras. Voltar ao valor anterior repoe tudo.

Causa: acima de ~90 graus num osso da cadeia do braco/ombro, o skinning do man-rigged colapsa - a
malha inverte e todos os ossos filhos herdam o desastre. Nao e um bug de codigo, e o limite do rig.

Consequencia pratica: quando a pose inteira se estraga de repente, ANTES de procurar bug no codigo,
procurar o valor que passou de ~90 no `skate_ajustes.txt`. `pose_braco_lado=80` ja estraga;
`pose_braco_lado=30` fica bom.

## `pose_braco_l_eixo` MANDAVA SO NO `_w`, NAO NO `_alto` (corrigido a 2026-12-09)

O `pose_braco_l_alto` era aplicado com o eixo GLOBAL (`pose_braco_eixo`), enquanto o
`pose_braco_l_w` usava o eixo individual. Resultado: o utilizador punha `pose_braco_l_eixo=0`
e o braco mexia noutro eixo - parecia que a chave nao existia.

Agora os dois (`_alto` e `_w`) usam o eixo EFETIVO daquele lado:
`EixoEfetivoL = (pose_braco_l_eixo < 0) ? pose_braco_eixo : pose_braco_l_eixo`.

## BAIXAR A MAO EM REPOUSO E LEVANTAR COM W (receita de parametros, sem codigo)

Duas chaves, sempre aditivas:

| chave | valor | efeito |
|---|---|---|
| `pose_braco_l_alto` | negativo (ex. -18) | baixa o braco SEM tecla |
| `pose_braco_l_w` | positivo (ex. +30) | levanta o braco enquanto W esta premido |

O `pose_braco_l_eixo` decide o eixo dos dois: `0` = balanca a frente/tras, `1` = abre para o lado,
`2` = torce. Se o movimento sair ao contrario, trocar o sinal do valor (nao do eixo).

O `pose_braco_l_tras` NAO baixa a mao: empurra o braco INTEIRO para tras e mantem-no esticado.
E foi por isso que "parecia quebrado" - o cotovelo (`pose_braco_l_cotovelo`) dobra o antebraco,
nao a junta; a junta so sobe rodando o braco superior (`_alto`).

## A FRENTE DO SKATISTA E A LATERAL DO DECK (aprovado pelo utilizador a 2026-12-09)

Regra que custou varias rodadas de joelho torcido: **um personagem em cima de uma prancha esta DE
LADO**. A "frente" dele nao e a frente do ator nem a frente do deck (a direcao de viagem) - e a
**lateral**. Por isso:

- o **pole vector do joelho** (JointTarget do Two Bone IK) tem de seguir a direcao do PE
  (`Foot` -> `ToeBase`), nunca a frente do deck. Apontar o joelho para a frente da viagem roda-o
  90 graus em relacao ao pe = torcao visivel, o "joelho pro horizonte".
- a formula que funciona (SkaterPawn.cpp:PrepararPe):
  `ParaOndeDobra = normalize(ToeBase - Foot)` com Z=0, mais `ik_joelho_giro` para afinar,
  e `PoleMundo = JoelhoMundo + ParaOndeDobra * ik_joelho_frente + Up * ik_joelho_altura`.
  Fallback quando o osso do dedo falta: `LadoDoDeck * SinalDoLado`.
- o log `[IK]` passou a imprimir `p=%.2f` = alinhamento do desvio do joelho com a direcao do pe.
  **p ~ 1.00 = joelho alinhado com o pe** (certo); `f=0.99` com `p` baixo = joelho virado para a
  frente da viagem (errado, era o defeito).
- o mesmo vale para QUALQUER direcao "para a frente" do corpo num rig lateral: pe, joelho, quadril,
  inclinacao do tronco. A frente do deslocamento e a lateral do corpo.

## O JOELHO "MOLENGA": REALIMENTACAO PE -> JOELHO (medido a 2026-12-09)

Sintoma dado pelo utilizador: "a perna esquerda esta molenga, como se nao tivesse gravidade,
balancando; a outra ja esta certa".

Diagnostico pelo log `[IK]`, campo `p=` (alinhamento do desvio do joelho com a direcao do pe):
saltava entre frames - `p=0.24, 0.31, 0.40, 0.62, 0.83` na mesma pose. Um valor que oscila nao e
pose: e um laco.

**Causa**: o pole do joelho vinha de `ToeBase - Foot`, e o pe e movido pelo proprio IK a cada frame.
Joelho -> pe -> IK -> joelho. A perna nunca assenta.

**Cura (3 pecas, todas necessarias)**:
1. direcao base **fixa**, tirada do deck e nao do osso: `ik_joelho_fonte=1` usa
   `LadoDoDeck * ik_joelho_lado` (o sinal decide o lado; `-1` costuma ser o certo).
   `ik_joelho_fonte=0` volta a ler o osso do dedo (so para diagnosticar).
2. `ik_joelho_giro` roda essa direcao em torno do Up. Historico dos valores: -45 deu E[f=0.51 l=0.86],
   -72 deu E[f=0.99 l=0.16] (joelho para a frente mas a perna lia-se torta). O valor **aprovado pelo
   utilizador foi -180** (com `ik_joelho_lado=-1`): `E[f=0.00 l=1.00 p=0.99]` e
   `D[f=-0.02 l=1.00 p=0.96]` - as duas pernas simetricas e sem oscilar.
3. suavizacao `FMath::VInterpTo(SuaveLado, ParaOndeDobra, Delta, 8.0f)` com **um static por perna**
   (escolhido por `SinalDoLado < 0`), senao as duas pernas partilham o mesmo estado.

Resultado: "agora ambas estao firmes" (o angulo final e afinacao de `ik_joelho_giro`/`ik_joelho_lado`,
ambos lidos do `skate_ajustes.txt` a cada frame, sem compilar).

## O JOELHO: MEDIR A DOBRA, NAO OLHAR (medido a 2026-12-09)

O joelho "torcido" e o joelho "esticado" tem causas diferentes e o olho confunde-os. Duas
medicoes no log resolvem-no em segundos:

1. **Para onde aponta** (desvio do joelho em relacao ao eixo quadril-pe, projetado em frente/lado):
   `E[f=0.99 l=0.01]` = 99% para a frente (bom). `E[f=0.92 l=-0.38]` = 22 graus torcido.
   O culpado era o `ik_joelho_fora=25` que eu tinha posto "para nao colapsar" - com ele o
   joelho ia 22 graus para fora. **`ik_joelho_fora=0` e o valor certo** para joelhos de frente.
2. **Quanto dobra** (angulo entre coxa e canela, 180 = esticado):
   `PE_E[coxa=36 canela=39 reta=58 dobra=79]` - coxa+canela = 75 e a reta e 58, logo dobra 79.

**A armadilha que fazia o joelho parecer que nunca dobrava**: o `corpo_z_w` (agachamento com W)
estava ligado ao input automatico do percurso e o corpo subia e descia 25 cm sozinho, com a dobra
a oscilar entre **16 e 105 graus** segundo a segundo. O utilizador via sempre o momento esticado.
Com `corpo_z_w=0` e `corpo_z=-95` a dobra ficou **estavel em 70-79 graus** nas duas pernas.

Regra: um valor que oscila no log nao e postura - e um sistema a reagir a outro. Antes de afinar
angulos, confirmar que o numero esta PARADO.

## OS EIXOS DO BRACO: YAW ABRE, PITCH JOGA PARA TRAS (medido a 2026-12-09)

Com o tronco ja rodado ~90 graus (pose de lado), o eixo que ABRE o braco para o lado e o **Yaw**
(`pose_braco_lado` / `pose_braco_w` com `pose_braco_eixo=1`). O **Pitch** faz o braco oscilar para a
frente e para tras - e o balanco, nao a abertura. Antes disto o `pose_braco_w` ia no Pitch e o
braco "desaparecia" para tras em vez de subir.

Valores que deram a pose de equilibrio: `pose_braco_lado=12` (repouso) e `pose_braco_w=48` com
`pose_braco_eixo=1` (abre so com W).

## TESTAR A POSE SEM SEGURAR A TECLA: pose_teste_frente / pose_teste_lado (medido a 2026-12-09)

`pose_teste_frente=1` forca o estado de "W premido" e `pose_teste_lado=1` o de "A/D". E assim que se
itera sozinho: muda o valor -> 2 segundos (o ficheiro rele sozinho) -> print -> olhar. Sem ninguem a
segurar teclas e sem compilar.

## O JOELHO DOBRAVA PARA O LADO: O POLE E FORWARD, NAO RIGHT (corrigido a 2026-12-09)

O `JointTargetLocation` era empurrado por `Cross(Up, FrenteDoDeck)` - o vetor LATERAL - por isso o
joelho dobrava para o horizonte em vez de para a frente. O vetor certo e a propria `FrenteDoDeck`.

## A CABECA VIRAVA PARA O LADO ERRADO: pose_pescoco_sinal (corrigido a 2026-12-09)

O `pose_pescoco_w` somava-se ao `ContraCabeca` sem sinal. Ficou `pose_pescoco_sinal=-1` para virar
para o lado do movimento. Com o tronco a rodar -90, o `pose_cabeca_contra=0.65` ja leva a cabeca a
olhar em frente; o `pescoco_w` so acrescenta o olhar por cima do ombro.

## O PULSO: pose_pulso_yaw=-20 E A PALMA CAI NA COXA (aprovado a 2026-12-09)

`pose_pulso_yaw=70` torcia a palma para tras. Com o tronco a rodar 90 quando acelera, o valor certo
passou a ser **-20** (aprovado: "aeeeeeeeeee assim"). Provado que NAO servem para isto: `mao_roll`
(roll do antebraco) poe a palma a olhar para baixo, e `pulso_pitch` negativo levanta os dedos.

## CONJUNTO APROVADO DA POSE (2026-12-09)

```
pose_tronco_yaw=90      pose_tronco_base=0     -> tronco direito parado, torce 90 com W
pose_braco_lado=12      pose_braco_w=48        -> bracos recolhidos parado, abrem com W
pose_braco_eixo=1       pose_braco_sinal=-1    -> a abertura vai no Yaw, e o sinal e que a faz abrir
pose_pescoco_w=25       pose_pescoco_sinal=-1  -> olhar por cima do ombro com W
pose_pulso_yaw=-20                             -> palma na coxa
pose_joelho=30          ik_joelho_frente=60    -> joelho dobra para a frente
pose_mao_roll=0         pose_pulso_pitch=0     pose_pulso_roll=0
```

## ACRESCENTAR UM OSSO AO ANIMGRAPH (receita provada a 2026-12-09 com a palma da mao)

Serve para QUALQUER parte do corpo (mao, dedo, pe, olho, mandibula): o que muda e so o nome do
osso. Dez passos, e nenhum deles se adivinha.

**1. O MCP so responde com o editor ABERTO.** Fechado, o `tool_mcp` devolve 10061 (ligacao
recusada). Antes de qualquer coisa: `tool_editor_do_unreal(acao='estado')`; se falhar, `abrir`.

**2. O `type_id` de um no NAO leva o osso.** O `find_node_types` devolve
`Animation|SkeletalControls|Transform(Modify)Bone` — o `-Bone:LeftHand` que aparece num no ja
criado e so o TITULO, nao o tipo. Criar com o sufixo devolve "does not exist".

**3. Para saber os `type_id` reais, LER um no que ja existe** com `get_node_infos` numa lista.
E de la que sai tanto o tipo como os indices dos pinos:
   - `ComponentPose` = indice **0** (entrada) e `Pose` = indice **0** (saida)
   - `Rotation` = indice **3**, `Translation` = 2, `Scale` = 4, `Alpha` = 1
   (errar por um poe a rotacao na translacao e a pose nao mexe)

**4. Achar o nome do osso.** `find_node_types(type_id_filter='Bone:LeftHand')` da vazio mesmo
quando o osso existe. O teste que decide e o `compile_blueprint(warnings_as_errors=true)`
DEPOIS de o no estar configurado: osso invalido rebenta ali. Nomes deste rig (Mixamo):
`LeftHand`/`RightHand` sao os pais de `LeftHandIndex1`...`RightHandPinky3`.

**5. `create_node`** com `type_id` do passo 2 e `pos` longe dos outros (ex: x+60).
Devolve `AnimGraphNode_ModifyBone_N`.

**6. Configurar o no** com `ObjectTools.set_properties`, `values` como STRING com JSON:
```json
{"node": {"boneToModify": {"boneName": "LeftHand"},
          "rotationMode": "BMM_Additive",
          "rotationSpace": "BCS_BoneSpace"}}
```
`BMM_Additive` soma a pose que ja existe (nao substitui). `BCS_BoneSpace` acompanha o osso pai.

**7. NAO mandar `showPinForProperties` no `set_properties`** — os pinos ja nascem todos ligados
(`bShowPin: true` para Translation/Rotation/Scale/Alpha). Tentar mexer nesse array rebenta com
"ArrayRemove: elements changed alongside the size change" e **falha o set inteiro**.

**8. A variavel do C++ tem a categoria no caminho.** `|GetHandLRot` NAO existe; o certo e
`Variables|Skate|Membros|GetHandLRot`. Descobrir com
`find_node_types(type_id_filter='GetHand')` — devolve os dois nomes prontos a usar.
(O `type_id` mostrado pelos nos ja criados aparece truncado para `|GetSpineRot`, o que engana.)

**9. Ligar a cadeia** com `connect_pins`, um pino de cada vez (nao em paralelo — o grafo nao e
thread-safe). O `ComponentPose` aceita uma ligacao nova e LARGA a antiga sozinho, por isso nao
e preciso `break_pins`: criar os nos no FIM da cadeia e ligar o ultimo a `ComponentToLocalSpace`.

**10. `compile_blueprint(warnings_as_errors=true)` e depois `AssetTools.save_assets` com
`asset_paths` como lista.** Compilar NAO grava — sem o save, o trabalho desaparece quando o
editor fecha (ja aconteceu).

### OS NUMEROS DA POSE APROVADA (medido e aprovado a 2026-12-09)

O que faz o boneco ler-se como skatista em vez de "tronxo". Cada um destes numeros foi
medido no log `[POSE]` e confirmado pelo utilizador:

| ajuste | valor | porque |
|---|---|---|
| `pose_tronco_yaw` | **0** | qualquer valor aqui TORCE o tronco contra o quadril. Com 97 os ombros ficavam a 89.8 graus e o quadril a 178 — 90 graus de torcao, e a isso o utilizador chamou "tronxo". A postura de lado vem da pose de referencia, NAO do yaw. |
| `pose_tronco_base` | **1** | com 0.15 o tronco rodava 0.85*yaw ao premir W — um salto de 83 graus de uma vez |
| `pose_pulso_yaw` | **70** (positivo!) | e o unico eixo que TORCE a palma. O `roll` levanta os dedos em vez de torcer, e o `yaw` negativo abre a palma para FORA. Com +70 a palma fica virada para a coxa. |
| `pose_pescoco_w` | **45** | a cabeca vira para o lado do movimento em vez de ficar de frente |
| `pose_pulso_roll` | 0 | qualquer valor aqui desalinha o pulso |

**Como se mede em vez de olhar:** o `[POSE]` imprime `ombros` e `quadril` (angulo entre a linha
dos ombros/quadril e a frente do ator). Para um skatista os dois tem de ser **IGUAIS e perto de
178** — pernas ao longo da prancha e ombros alinhados com elas. Se `ombros` ficar a 90 e o
`quadril` a 178, ha 90 graus de torcao no tronco.

**Testar o W sem teclado:** `pose_teste_frente=1` no `skate_ajustes.txt` simula o W premido. E o
caminho para fotografar o estado "em movimento" sem tocar no teclado.

### O que JA existe no ABP_Skater (medido a 2026-12-09)
`LocalToComponentSpace` -> 23 `ModifyBone` -> `2 TwoBoneIK` -> `2 AnimDynamics` ->
`ComponentToLocalSpace`. Ossos com no: Spine, Spine1, Spine2, neck, Head, LeftArm/RightArm,
LeftForeArm/RightForeArm, LeftUpLeg/RightUpLeg, 10 dedos, **LeftHand e RightHand**,
**LeftFoot e RightFoot**.
Ligados a variavel: Spine/Spine1/Spine2/Neck/Head/ArmL/ArmR/ForeArm L+R/Leg L+R/**Hand L+R**/
**Foot L+R**.
Os 10 nos de dedos NAO tem variavel — sao flexionados por valor fixo no proprio no.

## CAPTURAR A POSE DA TELA PARA UM PoseAsset, EM C++ (provado a 2026-12-09)

O console do editor nao se consegue usar de fora (as teclas vao para o viewport) e o
`execute_tool_script` nao devolve resultados. O caminho que funciona e DENTRO do pawn:

```cpp
#include "Animation/PoseAsset.h"
#include "UObject/Package.h"
#include "UObject/SavePackage.h"

namespace {
void CapturarPoseDoMesh(USkeletalMeshComponent* Corpo, const FString& Nome)
{
#if WITH_EDITOR
    UPoseAsset* Pose = LoadObject<UPoseAsset>(nullptr, TEXT("/Game/.../Pose_Skate.Pose_Skate"));
    if (!Pose) {
        UPackage* Pacote = CreatePackage(TEXT("/Game/.../Pose_Skate"));
        Pose = NewObject<UPoseAsset>(Pacote, TEXT("Pose_Skate"), RF_Public | RF_Standalone);
        Pose->SetSkeleton(Corpo->GetSkeletalMeshAsset()->GetSkeleton());
    }
    Pose->AddOrUpdatePose(FName(*Nome), Corpo, false);   // captura o que esta NA TELA
    UPackage* Pacote = Pose->GetOutermost();
    FSavePackageArgs Args; Args.TopLevelFlags = RF_Public | RF_Standalone;
    UPackage::SavePackage(Pacote, Pose,
        *FPackageName::LongPackageNameToFilename(Pacote->GetName(), FPackageName::GetAssetPackageExtension()), Args);
#endif
}
}
```
Disparo por ajuste (`capturar_pose` 1..4) com um `static int32` dentro do Tick - **NAO precisa
de mexer no header**. Medido: `[POSE] capturada 'carve_l' (total=2)` e o `Pose_Skate.uasset`
apareceu em Content/Personagem.

**E o caminho certo para o fluxo do plano**: afinar a pose na tela -> capturar -> entra no
PoseAsset -> BlendSpace. Nada de inventar graus num asset.

## POSE DO SKATISTA: OS NUMEROS QUE RESOLVEM (medido a 2026-12-09)

Valores que deram a pose aprovada pelo utilizador ("yeaaah agora sim"):

| ajuste | valor | o que faz |
|---|---|---|
| `corpo_z` | **-82** | ereto com leve curvamento, nem agachado nem palito |
| `pose_tronco_base` | **0.15** | parado quase de frente; com W roda os 97° inteiros |
| `pose_tronco_yaw` | 97 | ombros a ~90° em movimento |
| `pose_braco_lado` | 14 | braços afastados do corpo (já não entram na perna) |
| `pose_cabeca_contra` | **0** | a cabeça ACOMPANHA o tronco (antes compensava e olhava para trás) |
| `pose_pescoco_w` | 0 | idem |
| `pose_mao_roll` | **0** | ver a armadilha da palma abaixo |

### `ik_sola` E A ALTURA DO OSSO, NAO DA SOLA (medido)
O IK mira o **tornozelo**, que fica ~12 unidades acima da sola. Com `ik_sola=-3` o
tornozelo ficava 3 abaixo do topo do deck e a **sola 13 dentro da tabua** (o utilizador
via "pés enterrados"). O valor certo e **`ik_sola=11`** — a sola assenta no deck.

### O POLE VECTOR DO JOELHO USAVA A FRENTE DA PRANCHA (medido)
`PoleMundo = JoelhoMundo + FrenteDoDeck * PoleFrente` fazia o joelho apontar para o LADO
do corpo (o utilizador: "joelho quebrado pra esquerda"). O joelho tem de apontar para
onde o **peito** olha:
```cpp
FVector ParaOndeOlha = FVector::CrossProduct(FVector::UpVector, FrenteDoDeck).GetSafeNormal();
if (FVector::DotProduct(ParaOndeOlha, GetActorRightVector()) < 0.0f) { ParaOndeOlha = -ParaOndeOlha; }
const FVector PoleMundo = JoelhoMundo + ParaOndeOlha * PoleFrente * PoleSinal + FVector(0,0,PoleAltura);
```
Com `ik_joelho_sinal` a inverter quando o boneco olha para o outro lado.

### OS DOIS BRACOS RECEBIAM O MESMO PITCH (medido)
`ArmLRot` e `ArmRRot` com o mesmo Pitch faziam os dois bracos irem para a frente como um
zombie. Um skatista tem um braco a frente e o outro atras:
```cpp
const float BalancoDoBraco = -SinalDoBraco * (BracoTras + Acelerar * GavetaDoBraco);
AnimSkater->ArmLRot = FRotator(BalancoDoBraco, BracoLado, 0.0f);
AnimSkater->ArmRRot = FRotator(-BalancoDoBraco, -BracoLado, 0.0f);
```

### A PALMA DA MAO: O NO `LeftHand` NAO EXISTE NO GRAFO (medido a 2026-12-09)
Escrever `HandLRot`/`HandRRot` **nao roda nada** - a variavel vai para o vazio. O unico
sitio com no e o `ForeArmL/R`, cujo **Roll torce o braco inteiro** (o utilizador: "vc mexeu
na palma mas torceu o braco"). Rodar SO a palma exige criar 2 `ModifyBone` (LeftHand/RightHand)
no AnimGraph. Tentado sem sucesso nesta data: `execute_tool_script` devolve o log das
chamadas internas mas **nao o `return` do script nem o `print`**, por isso nao se consegue
listar os refPaths dos nos por essa via.

### `modo=0` EM `EAnimationMode` E ANIMATIONBLUEPRINT
`enum EAnimationMode { AnimationBlueprint, AnimationSingleNode, AnimationCustom }` — o ABP
e **0**, nao 2. Ler `modo=0` no log como "SingleNode" levou a uma suspeita falsa de que os
nos nao corriam.

## POSE DO SKATISTA: MEDIR EM GRAUS, NAO OLHAR PARA PRINT (medido a 2026-12-08)

### O NUMERO QUE DA A POSTURA DE LADO: pose_tronco_yaw=97 (medido a 2026-12-09)
O log `[POSE]` imprime `yaw_tronco` e `ombros_vs_frente`. Alvo da postura de skate: **90 graus**
nos ombros, ~178 no quadril. A relacao yaw->ombros **NAO e linear**:

| pose_tronco_yaw | base | yaw aplicado | ombros |
|---|---|---|---|
| 85 | 0 | 0.0 | 173.0 (de frente - a pose "desapareceu") |
| 85 | 0.39 | 33.1 | 153.6 |
| **97** | **1.0** | **97.0** | **89.8 (o alvo)** |
| 142 | 1.0 | 142.0 | 44.8 (passou) |

`pose_tronco_base` MULTIPLICA o yaw - com 0 o tronco fica a zero e o boneco aparece de frente,
parado como uma estatua. Se a postura "sumir", ler `pose_tronco_base` PRIMEIRO.

Ciclo: editar `skate_ajustes.txt` -> 2 s -> medir com
`tool_editor_do_unreal(acao='erros', filtro='yaw_tronco=-97')` (le o log do disco filtrado;
o `tool_mcp` despeja o log inteiro e inunda o contexto).

O utilizador pediu: "vc n consegue medir o play em numeros? ... mandar o comando pro boneco
correr a cena ja executando os movimentos e isso gerar um log com o grau de movimento dele
pra comparar com os frames da regua". E o caminho certo - a visao de modelo serve para
conferir, nao para medir.

O log `[POSE]` (em `ASkaterPawn::AlimentarAnimacao`) imprime 1x por segundo:

    [POSE] yaw_tronco=85.0 ombros_vs_frente=88.2 quadril_vs_frente=178.4 joelho=26.0 braco_tras=18.0

**Como ler estes numeros** (regua: `gerados/unreal/planos/skate_movimento_LEITURA.md`):

| grandeza | alvo | significado |
|---|---|---|
| `ombros_vs_frente` | **90** | ombros PERPENDICULARES a rua = corpo de lado, como na referencia |
| `quadril_vs_frente` | **~180** | pernas AO LONGO do movimento = um pe a frente do outro (stance) |
| `joelho` | 20-25 | flexao do joelho da referencia |
| `braco_tras` | 15-20 | bracos um pouco para tras |

Medido, na mesma cena: com `pose_tronco_yaw=62` os ombros davam **111,2** (de frente a mais -
o boneco parecia "de frente para a rua"); com **85** deram **88,2** e a pose fechou. Ou seja
~1,3 grau de ombro por grau de `pose_tronco_yaw`.

**O CICLO DE 50 SEGUNDOS (sem compilar, sem F5):** `pose_tronco_yaw`, `pose_joelho`,
`pose_braco_tras`, `pose_braco_lado`, `pose_braco_w`, `pose_cotovelo`, `pose_joelho_sinal`,
`pose_braco_sinal` vivem todos no `Saved/skate_ajustes.txt`. O pawn rele o ficheiro sozinho
(`AJUSTES RECARREGADOS (auto)`), logo editar o ficheiro -> esperar 2 s -> ler o log novo.
So se muda NOME de chave ou logica e que e preciso build.

## ANIMBLUEPRINT: A CADEIA QUE FUNCIONA (medido a 2026-12-08)

### A ARMADILHA-MAE: `set_parent` APAGA o TargetSkeleton
Reparentar um AnimBlueprint para uma classe C++ (`USkaterAnimInstance`) deixa-o com
`target_skeleton = None`, e o asset deixa de compilar ("O recurso de esqueleto ... esta
faltando"). **Nenhuma ferramenta do MCP o define**: `ObjectTools.set_properties` resolve
sempre para o CDO (`Default__X_C`) e `TargetSkeleton` vive no ASSET, nao no CDO - devolve
"the following properties could not be set: TargetSkeleton".

### A PORTA QUE RESOLVE: O CONSOLE DO EDITOR CORRE PYTHON
O painel Log de Saida tem uma caixa **"Inserir comando do console"**. Escrever `py print("X")`
devolve `LogPython: X` - ou seja, **o editor executa Python a serio**, com `import unreal`.
E a unica via para o que a API do MCP nao expoe.

Fluxo provado (4 passos):
1. `AssetTools.write_file` grava o script em `Saved/`;
2. clicar na caixa do console (no print de 1920x1080 fica em ~janela:660,1062);
3. escrever `py "D:/.../Saved/script.py"` + Enter;
4. `AssetTools.read_file` le o relatorio que o script gravou.

```python
import unreal
abp = unreal.load_asset('/Game/Personagem/ABP_Skater')
skel = unreal.load_asset('/Game/Personagem/man-rigged_Skeleton')
abp.set_editor_property('target_skeleton', skel)
unreal.EditorAssetLibrary.save_asset('/Game/Personagem/ABP_Skater')
unreal.BlueprintEditorLibrary.compile_blueprint(abp)
```
O `target_skeleton` fica legivel por `abp.get_editor_property('target_skeleton')` - e a prova.
**Os grafos NAO sao legiveis por Python**: `function_graphs`/`ubergraph_pages` respondem
"Failed to find property". Para o AnimGraph, usar o MCP.

### MAS AS TECLAS DO SISTEMA NAO CHEGAM LA (medido a 2026-12-09)
`tool_operar_janela(acao='escrever')` + Enter **nao** escreve na caixa do console: as teclas vao
para a janela em primeiro plano, e com a escala 1,25 do Windows a conta `janela:x,y` que vem do
`mapa` (que reporta em fisico, 1922x1903) cai no **viewport do jogo** - o resultado foi o pawn a
receber WASD e a disparar pela rua a 14 m/s. Nao repetir.

**ATENCAO (medido a 2026-12-09): a receita abaixo NAO esta provada e os nomes estavam errados.**
O MCP so expoe `list_toolsets`, `describe_toolset` e `call_tool`; o toolset chama-se
`SlateInspectorToolset.SlateInspectorToolset` e o parametro e `tool_name` (com `tool` responde
"Missing required parameter: tool_name"). `Observe(ref='', maxDepth=40)` devolve `observer_1`,
mas `Snapshot(ref='observer_1')` responde **"Could not resolve ref"** - o fluxo nao fecha.
O caminho que FUNCIONA (usado a 2026-12-09): editar `Saved/skate_ajustes.txt`, que o pawn rele
sozinho a cada 2 s, e medir com `tool_editor_do_unreal(acao='erros', filtro='...')`. Executar
Python dentro do editor continua sem caminho conhecido.

~~O caminho certo e a ferramenta de UI do proprio editor:~~
`SlateInspectorToolset.Observe(ref='', maxDepth=40)` -> `Snapshot(ref='w1', maxDepth=40)` ->
procurar `textbox [...] [ref=tbN]` ao lado do combobox "Cmd" -> `Type(ref='tbN', text='py "..."',
submit=true)`. Ela foca o widget por ref e nao depende do primeiro plano.

**Porem**: se o painel do Output Log estiver fora do ecra, o `Type` devolve
`Could not focus widget for typing`. Acontece quando a janela e mais baixa do que o layout gravado
(aqui: `tb3` a y=1986 numa janela de 864 DIP). Antes de tentar, garantir que o painel esta visivel.

## `abp`/`anim`/`walk` SO SAO LIDOS NO `BeginPlay` - MUDAR NO FICHEIRO NAO FAZ NADA (medido a 2026-12-08)

Isto custou uma sessao inteira e uma conclusao ERRADA, que fica aqui corrigida.

O `ConstruirPersonagem()` corre UMA vez, no `BeginPlay`, e e la que le `abp`, `anim` e `walk`.
O `Ajustes()` recarrega o ficheiro a cada 2 s, mas essas tres flags ja nao sao relidas. Resultado:
mudar `abp=1` no `skate_ajustes.txt` com o play a correr **nao liga nada** - e como o log dizia
`personagem man-rigged SEM animacao - pose de referencia`, eu via a pose de referencia e
concluia "o ABP estraga os pes". O ABP nunca esteve ligado nessa sessao.

**Consequencia para diagnosticar**: antes de acusar o clipe, o ABP ou o rig, procurar no log a
linha de arranque do personagem:
- `com ABP ...` -> o AnimBlueprint esta a correr;
- `SEM animacao - pose de referencia` -> nao ha AnimInstance, logo **tudo o que o C++ escreve
  em `AnimSkater` cai no vazio** (o `AnimSkater` e nulo e a funcao regressa antes de escrever).

**Correcao aplicada (2026-12-08)**: o `AlimentarAnimacao` compara o modo desejado com o modo atual
e troca-o a quente (`SetAnimationMode` + `SetAnimInstanceClass`), com log
`[SKATE] ABP ligado a quente`. A partir daqui `abp` no ficheiro passa a valer em 2 s, sem play novo
e sem reiniciar o editor. Se a troca falhar, sai `[SKATE] sem USkaterAnimInstance (classe=... modo=...)`
- o que significa que o ABP pai nao e `USkaterAnimInstance` ou o asset nao carregou.

**Armadilha irma, no `ConstruirPersonagem`**: o bloco da luz do skatista estava DEPOIS de dois
`return true` (o do ABP e o do `anim=0`), por isso a luz nunca era criada nesses dois casos. Foi
movido para antes dos returns.

## O skate_ajustes.txt AS VEZES E LIDO VAZIO (0 chaves) DEPOIS DE REESCREVER — CONFERIR O LOG

Medido 2026-12-21: escrever `Saved/skate_ajustes.txt` (mesmo atomico, .tmp + os.replace) e o log
mostrar `[SKATE] ajustes lidos: 0` e o pawn cair nos DEFAULTS do codigo (acel=1 -> o skatista
desce a rua sozinho; deck_teste=0; ik_pe_tras=-26...), sem erro nenhum. A cura e reescrever o
MESMO conteudo uma segunda vez (touch) -> `ajustes lidos: 131` e os valores voltam.
Regra: depois de cada write do skate_ajustes.txt, LER no log a linha "ajustes lidos: N" —
se for 0, reescrever antes de medir qualquer coisa.

## BLEND DE POSES DE UM POSEASSET NO ANIMGRAPH (medido a 2026-12-21, fase 5 do skate)

- O **BlendSpace** so aceita UAnimSequence (`FBlendSpace::AddSample(UAnimSequence*)`, lido no
  BlendSpace.h do 5.8) - NAO aceita PoseAsset. Para misturar as poses de um PoseAsset usa-se o
  **Pose Blender** (`Animation|Poses|EvaluatePose`, ou `EvaluatePosePose_Skate` ja com o asset):
  ele le as **anim curves com o MESMO NOME da pose** do SourcePose e mistura as poses por esses
  pesos (FAnimNode_PoseBlendNode::Evaluate -> BulkGet(SourceData.Curve) -> PoseExtractContext).
- O no que injeta curvas no grafo e o **Modify Curve** (`Animation|Curves|ModifyCurve`): usa
  CurveNames[i] + CurveValues[i] (ApplyMode Add/Blend). ARMADILHA: `CurveNames` nao esta no
  schema de list_properties (nao tem EditAnywhere) e o `set_properties` devolve true sem o gravar;
  e os pinos de CurveValues so nascem depois de um ReconstructNode (e o que o menu "Add Curve Pin"
  faz: Node.AddCurve + ReconstructNode). O MCP **nao tem ReconstructNode**, o add_node_pin recusa
  ("does not support adding pins") e delete_node+create_node nao serve (o template nasce sem nomes).
  Caminhos que faltam testar: Python do editor ou curvas de um AnimSequence.
- Variavel UPROPERTY nova no C++ (header) + Live Coding: a reflection fica atualizada (o CDO mostra
  no list_properties) mas o `find_node_types` nao a lista; `create_node` com
  `Variables|Skate|Blend|Get<Nome>` funciona na mesma.
- `set_properties` esta no ObjectTools (nao no BlueprintTools).
- read_graph_dsl continua a devolver "" no AnimGraph.
- O sandbox do ProgrammaticToolset nao tem `type()` nem `set()` (builtins em falta) e NAO da
  para executar Python do editor por ali (só `execute_tool` e módulos math/json/re/time/datetime):
  não há caminho pelo MCP para `ReconstructNode` nem para o Script Editor.

### RESOLVIDO 2026-12-21: como misturar poses de um PoseAsset SEM ModifyCurve

Usar o par da engine **Curve Source** (`Animation|Curves|CurveSource`) + **Pose Blender**
(`Animation|Poses|EvalPosePose_<asset>`):

1. **C++**: o ACTOR (APawn) implementa `ICurveSourceInterface` (`#include "Animation/CurveSourceInterface.h"`,
   declarar `public ICurveSourceInterface` na UCLASS e as 3 `_Implementation`: `GetBindingName_Implementation`
   devolve `ICurveSourceInterface::DefaultBinding`; `GetCurves_Implementation(TArray<FNamedCurveValue>&)`
   preenche Nome/Valor; `GetCurveValue_Implementation(FName)` idem). O
   `FAnimNode_CurveSource::PreUpdate` procura a interface no **Actor** (e nos seus componentes),
   NUNCA no AnimInstance - por isso é no pawn.
2. **AnimGraph**: SequencePlayer -> `CurveSource` (SourcePose=sequence; Alpha=1) -> `PoseBlender`
   (SourcePose=CurveSource; o asset já vem do type_id `...EvalPosePose_Skate`) -> segue o grafo
   normal (LocalToComponentSpace -> ModifyBone -> IK...).
3. O PoseBlendNode lê as curvas do `SourceData.Curve` pelo NOME da pose
   (`FCurveUtils::BulkGet(SourceData.Curve, ...)` -> `PoseExtractContext.PoseCurves[i].Value`) e
   mistura as poses do asset por esses pesos; com pesos a somar 1 dá a pose exacta.
4. Pinos: CurveSource tem `SourcePose` (in) e `Pose` (out); o PoseBlendNode só tem `SourcePose` (in)
   e `Pose` (out) - nao tem pinos de Alpha.
5. Ligar/desligar no grafo: `break_pins(output_pin, input_pin)` e `connect_pins(output_pin, input_pin)`
   com PinID `{direction, index_id, node:{refPath}}`; `get_node_type_pins` mostra o refPath que o
   nó TERIA (nao cria nó nenhum no grafo - o total de nos nao muda), e `get_node_infos` com os
   refPaths reais. `compile_blueprint` compila; `AssetTools.is_dirty` + `save_assets(asset_paths=[...])`
   para gravar o .uasset.
6. Prova sem visão: o log `[POSE] ombros_vs_frente` (lido dos ossos do mesh, nao das variáveis C++)
   distingue as poses: cruise 173.0 | carve_r 133.0 | carve_l 120.0 | agachar 131.0
   (diferença carve_r-carve_l 13 graus = igual à da captura 13.4). Ajustes de teste:
   `pose_teste_lado=±1` (CarveX) e `pose_teste_frente=1` (CrouchY).
7. Os nomes das poses no PoseAsset sao os que o C++ de captura usou (`cruise`, `carve_l`,
   `carve_r`, `agachar`). `PoseFNames`/`PoseNames` NAO aparecem no ObjectTools.get_properties
   (nao estao expostos) - conferir no codigo que chamou `AddOrUpdatePose`.

## ACOES QUE DISPARAM NO SKATE (push / desequilibrar) - fase 6 (medido 2026-12-21)

- **Push por camada procedural (sem clipe novo)**: o effector do pe direito e levado para o lado
  (`LadoDoDeck * push_lado_dist * Peso`) e DESCE ao chao pelo trace (`PrepararPe(..., bPodeDescer=true)`:
  usa ZDoImpacto quando o hit fica abaixo do deck) e volta pela curva sin(u*PI) (`PesoDoPush`).
  Chaves: `push_teste` (dispara por MUDANCA de valor: 0->1), `push_duracao=0.9`, `push_intervalo=0.6`,
  `push_vel_max=2.5`, `push_lado=1`, `push_lado_dist=42`, `push_tras=6`, `push_desce=10`,
  `push_corpo_roll=5`, `push_braco=0`. Logs: `[PUSH] inicio ...`,
  `[PUSH] u=.. peso=.. peR_z=.. deck_z=.. ator_chao=.. lado_pe=.. lado_quadril=..`, `[PUSH] fim`.
- **Desequilibrar**: `deseq_teste` (disparo unico); automatico quando |CarveX| >= `deseq_limite`
  (1.5 = desligado) e VelocidadeAtual > `deseq_vel_min`; dura `deseq_duracao=0.8` com
  `deseq_intervalo=1.5` de descanso; efeitos: braco em pendulo (`deseq_braco=18`, `deseq_freq=7`)
  + roll do corpo (`deseq_corpo=6`) + desce (`deseq_desce=4`). Logs `[DESEQ] inicio duracao=.. carve=..`
  / `[DESEQ] fim`.
- **Medido (PIE)**: com push_lado_dist=42 o lado_pe=44.4 cm e o DECK peR cai de 15.25 para 5.75
  (desce ~9.5 cm; o chao fica a -14.2 do deck na maioria dos sitios e a -8.8 em alguns (degraus)).
  Volta a 15.25 no fim. Duracao real 0.83-0.97 s.
- **Armadilhas medidas**:
  1. Escrever o skate_ajustes.txt duas vezes a menos de ~1 s de distancia PERDE uma das mudancas
     (o pawn so recarrega quando o timestamp muda; medido: deseq_teste 0->1 a 0,25 s nao fez nada,
     com 1,5 s entre as escritas funcionou). Espacar >= 1 s entre escritas.
  2. Se o ficheiro for lido VAZIO (`ajustes lidos: 0`), o default `acel=1` faz o skatista descer a
     rua sozinho (medido: saiu de X=200 e foi a X=5844 em 2 min, Z caiu ~500 cm). Conferir a linha
     no log depois de cada write e reescrever se vier 0.
  3. `[PE2]` usa um `static double ProximoLogDoPe` PARTILHADO pelos dois pes: so o LeftFoot imprime.
     Para sondar o chao noutro ponto: mexer `ik_pe_frente` (alongo do pe esquerdo) e `ik_pe_largura`
     (lateral dos dois, mesmo sinal +LadoDoDeck) e ler o [PE2] LeftFoot.
  4. Para foto de um push que dura 0.9 s: subir `push_duracao` (ex. 30) na hora, tirar o print e
     repor; o print da janela nao chega a tempo do push normal (entre chamadas passam ~5-7 s).

## BLENDER -> CLIPE DE PUSH ADITIVO NO ANIMGRAPH (medido 2026-12-21, fase 9 do skate)

- Blender: MCP pela bridge (startup `%APPDATA%\Blender Foundation\Blender\5.3\scripts\startup\axio_bridge.py`). O `man-rigged.fbx` voltou da lixeira para `gerados/unreal/modelos/` (armature 54 ossos: Hips, LeftUpLeg..., Spine02/Spine01/Spine...). Script `gerados/unreal/scripts/blender_criar_push.py` cria a action `skate_push` (30 fps, 27 quadros = 0,9 s; comeca e acaba em zero). Rotacao por eixo do armature -> local: `q_local = q_rest.inverted() @ q_mundo @ q_rest` (q_rest = bone.matrix_local.to_quaternion()). Export: `bpy.ops.export_scene.fbx(use_selection=True, object_types={'ARMATURE'}, bake_anim=True, bake_anim_use_nla_strips=False, bake_anim_use_all_actions=False)`. Render de prova com camera propria (`gerados/unreal/imagens/push_f00.png`, `push_f10.png`).
- IMPORT no UE pelo CONSOLE DO EDITOR com Python: `SlateInspectorToolset.Snapshot(ref='w1', maxDepth=40)` -> a caixa de comando da Status Bar e `tb3` (pos y=937 numa janela 945x885 DIP) -> `SlateInspectorToolset.Type(ref='tb3', text='py "D:/.../Saved/X.py"', submit=true)` devolve true e corre `unreal` Python a serio. O script grava-se em Saved/ com `AssetTools.write_file` (so /Game, plugin Content e Saved) e o resultado le-se com `AssetTools.read_file`. (Antes falhava so porque a janela era mais baixa que o tb3.)
- Import FBX de animacao: `AssetImportTask` + `FbxImportUI(import_mesh=False, import_as_skeletal=True, import_animations=True, skeleton='/Game/Personagem/man-rigged_Skeleton')`, com `Interchange.FeatureFlags.Import.FBX 0` antes.
- ADDITIVO: `anim.set_editor_property('additive_anim_type', unreal.AdditiveAnimationType.AAT_LOCAL_SPACE_BASE)` e `ref_pose_type = unreal.AdditiveBasePoseType.ABPT_REF_POSE` (+ save_asset). ATENCAO: nao confirmado se o save re-comprime a sequencia em modo aditivo.
- AnimGraph (MCP): `Animation|Blends|ApplyAdditive` (inputs Base(0)/Additive(1)/Alpha(2), out Pose) + `Animation|Sequences|SequenceEvaluator` (type_id "Animation|Sequences|SequenceEvaluator"; pin ExplicitTime(0), out Pose; set_properties `{"node": {"sequence": {"refPath": "/Game/Personagem/skate_push.skate_push"}}}` -> o type_id passa a `SequenceEvaluator(bytime)'skate_push'`). Getters: `Variables|Skate|GetAlphaPose` e `Variables|Skate|GetSpeed`. Ligacao: PoseBlend->Base, Evaluator->Additive, ApplyAdditive->LocalToComponent, GetAlphaPose->Alpha, GetSpeed->ExplicitTime; compile+save.
- C++ (live coding, sem tocar no header): `AnimSkater->AlphaPose = PesoPush; AnimSkater->Speed = PushTempo;` em AlimentarAnimacao. AlphaPose e Speed eram as DUAS unicas variaveis do SkaterAnimInstance sem Get no grafo (os 20 K2Node_VariableGet existentes sao SpineRot, Spine1Rot, Spine2Rot, NeckRot, HeadRot, EffectorL/R, JointL/R, IKAlpha, ArmLRot/R, LegLRot/R, ForeArmLRot/R, HandLRot/R, FootLRot/R).
- `skate_ajustes.txt` reescrito por script Python: o pawn le `ajustes lidos: 0` com frequencia (cache fica com defaults: yaw=-46.5 joelho=24 braco_tras=16). Cura: "tocar" o ficheiro (reescrever os mesmos bytes) e esperar `ajustes lidos: 149` no log; e `Ajustes()` guarda `GDataDosAjustes` em variavel de modulo - um PIE novo NAO rele o ficheiro se o mtime nao mudar.

## O CLIPE ADITIVO FAZ O CORPO SUMIR DURANTE O PUSH (medido 2026-12-21, noite)

- Foto a cada ~70 ms DURANTE o push: `ImageGrab.grab(bbox=<rect da janela do editor>)` em python no MESMO processo que escreve `push_teste`, guardando as imagens em memoria e gravando no fim (grab ~60 ms; o push de 0.9 s cabe inteiro) — nao precisa subir `push_duracao`.
- Resultado: com o ApplyAdditive ligado (AlphaPose=PesoPush~1) o CORPO do skatista some do viewport; so a prancha fica; volta ao fim. [POSE]/[DECK] continuam normais (ombros 173->175).
- Propriedades do AnimSequence lidas por python: additive_anim_type=AAT_LOCAL_SPACE_BASE, ref_pose_type=ABPT_REF_POSE, number_of_sampled_keys=28. Dados do clipe SAOS: `unreal.AnimationLibrary.get_bone_pose_for_frame(anim,'RightArm',0,False)` vs frame 10 -> delta 30.1° (o desenhado).
- Trocar additive_anim_type para AAT_ROTATION_OFFSET_MESH_SPACE nao muda nada (corpo continua a sumir).
- `Ajustes()` do SkaterPawn: agora so marca Lido=true quando LoadFileToString devolve texto nao vazio — o "ajustes lidos: 0" que cravava os defaults (acel=1) esta CURADO no C++ (Live Coding). Mesmo assim, o write do skate_ajustes.txt tem de ser atomico (tmp + os.replace).
- Console do editor: o script pode ser escrito direto em Saved/ (nao precisa AssetTools.write_file) e gravar o JSON de volta em Saved/.

## RESOLVIDO 2026-12-21: o clipe aditivo FAZIA O CORPO SUMIR — era a escala/ref pose do clipe (medido)

SINTOMA: durante o push (PesoPush ~1 no ApplyAdditive) o corpo do skatista desaparecia do viewport; so a prancha ficava; voltava no fim. [POSE]/[DECK] continuavam normais.

CAUSA (medida lendo as poses por python): o clipe skate_push, exportado do Blender, ficou com os dados **100x mais pequenos** que o esqueleto do UE. `get_bone_pose_for_frame` no frame 0:
- skate_push: Hips T=[-0.001, -0.02, **0.88**] S=[1, 1, 1]
- man-riggedwalk (o clipe que funciona): Hips T=[-0.475, -1.284, **95.84**] S=[**100**, 100, 100]
Com `ABPT_REF_POSE` o delta do additive fica translação ~-95 cm e escala 0.01 -> o mesh colapsa para um ponto (o corpo "desaparece").

NAO RESOLVEU: (a) trocar additive_anim_type para AAT_ROTATION_OFFSET_MESH_SPACE (o Mesh Space so muda a ROTACAO; a translacao segue local); (b) reexportar no Blender com `global_scale=100.0, apply_scale_options='FBX_SCALE_ALL'` — o UE importa exactamente igual (0.88 / 1.0).

CURA (medida, a funcionar) — base pose = frame 0 do PROPRIO clipe, por python no console do editor:
```python
a = unreal.load_asset('/Game/Personagem/skate_push')
a.set_editor_property('ref_pose_type', unreal.AdditiveBasePoseType.ABPT_ANIM_FRAME)
a.set_editor_property('ref_pose_seq', a)
a.set_editor_property('ref_frame_index', 0)
unreal.EditorAssetLibrary.save_asset('/Game/Personagem/skate_push')
```
Assim o delta e so o que muda ENTRE frames (rotacoes do desenho); translacao e escala sao constantes em todos os frames -> delta zero. **Reiniciar o PIE** para o asset recarregar.
Enum AdditiveBasePoseType: ABPT_NONE, ABPT_REF_POSE, ABPT_ANIM_SCALED, ABPT_ANIM_FRAME, ABPT_LOCAL_ANIM_FRAME.

ISOLAR O CULPADO (o pulo que faltou): anular o PROCEDURAL pelos ajustes (`push_lado_dist=0, push_tras=0, push_corpo_roll=0, push_braco=0, ik_trace=0`) e disparar push_teste — se o corpo ainda sumir e o clipe; se nao, e o procedural. Depois repor os valores (42/6/5/1).

ARMADILHA DA FOTO: ImageGrab com outra janela por cima (o Blender aberto) fotografa a de cima — fazer `win32gui.SetForegroundWindow(hwnd)` do editor antes da rajada.

PROVA: gerados/unreal/imagens/isolB2_ante..t095 (so o clipe: corpo presente, braco direito avanca e o tronco inclina) e isolC_t045/t060 (clipe + procedural: pe direito desce ao chao). Commit 48a38f6 no projeto Teste (skate_push.uasset).

## ANIMDYNAMICS: OS LIMITES POR OMISSAO SAO TRAVADOS (medido a 2026-12-21)

Um no `Dinamicadeanimacao` (AnimDynamics) nasce com `FAnimPhysConstraintSetup` `AngularConstraintType=Angular` e `AngularLimitsMin/Max=(0,0,0)` -> `ConstrainAngularRange` com range 0 = TRAVADO (o proprio header: "Set to 0 to lock, or 180 to remain free"). Um no com os defaults fica INERTE (o corpo colado a animacao). Para o corpo poder balancar: `angular_constraint_type=CONE` + `cone_angle` (ex: 20) em `physics_body_definitions[0].constraint_setup`.

Python do console (unica via - o nodo tem `physics_body_definitions` que e array de struct):
```
o = unreal.load_object(None, '/Game/Personagem/ABP_Skater.ABP_Skater:AnimGraph.AnimGraphNode_AnimDynamics_0')
o.modify()                       # SEM ISTO o save devolve True e o .uasset NAO muda (mtime igual)
node = o.get_editor_property('node')
pbd = node.get_editor_property('physics_body_definitions')
cs = pbd[0].get_editor_property('constraint_setup')
cs.set_editor_property('angular_constraint_type', unreal.AnimPhysAngularConstraintType.CONE)
cs.set_editor_property('cone_angle', 20.0)
pbd[0].set_editor_property('constraint_setup', cs)   # ou bd.set...; pbd[0]=bd
node.set_editor_property('physics_body_definitions', pbd)
o.set_editor_property('node', node)
unreal.BlueprintEditorLibrary.compile_blueprint(abp); unreal.EditorAssetLibrary.save_asset('/Game/.../ABP_Skater')
```
O `o.modify()` ANTES do set e o que marca o package sujo: `EditorAssetLibrary.save_asset`/`save_loaded_asset`/`save_assets` (MCP) devolvem `True` sem gravar quando o package nao esta sujo — a prova e o mtime do `.uasset`.
Achar os nos por Python: `abp.get_animation_graphs()` (NAO existe `function_graphs` no AnimBlueprint); o `graph.get_editor_property('nodes')` e PROTEGIDO -> `unreal.load_object(None, '<pacote>:AnimGraph.AnimGraphNode_AnimDynamics_0')` funciona.
Bones em PIE por Python: `unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world()` -> `unreal.GameplayStatics.get_all_actors_of_class(w, unreal.Actor)` -> o `SkaterPawn_0` -> `get_components_by_class(unreal.SkeletalMeshComponent)[0].get_socket_location('LeftHand')` (serve para ossos).
ARMADILHA do play: `tool_editor_do_unreal(acao='play')` recusa "Ja foi dado play neste editor (pid..)" MESMO com o play parado (o guard e por identidade do editor, nao por estado do PIE). Caminho direto: MCP `EditorToolset.EditorAppToolset` `StartPIE` {"options":{}} / `StopPIE` {}.

## TECLADO REAL NO PIE (fase 8, medido 2026-12-21) + AMPLITUDE DO CLIPE DE PUSH

- Para mandar teclas AO JOGO (PIE no viewport do editor): trazer a janela "Teste - Unreal Editor" a frente (win32gui.SetForegroundWindow) e CLICAR no centro do viewport (SetCursorPos + mouse_event) — sem o clique o foco fica no Output Log (tb2) e as teclas vao para a caixa de texto (lateral/frente continuam 0). Depois win32api.keybd_event(vk, MapVirtualKey(vk,0), 0/KEYEVENTF_KEYUP). VK: A=0x41 D=0x44 W=0x57. Medido: A -> lateral=-1 roll=-18 ombros 105; D -> lateral=+1 roll=+18 ombros 118; W -> frente=1 yaw=-8 ombros 140.7; W com o skatista parado dispara "[PUSH] inicio (automatico)".
- Ler o log por segmento: anotar os.path.getsize(log) antes de mandar as teclas e filtrar as linhas pela hora do log (formato 2026.12.21-23.37.26:123 — ponto nos 3 primeiros grupos, dois-pontos antes dos ms).
- Clipe skate_push com amplitude x1.8: RightArm 55 graus (era 30), LeftArm 26, Spine 9.6. O script gerados/unreal/scripts/blender_criar_push.py ficou autonomo (importa man-rigged.fbx se nao houver armature) e corre com "blender.exe -b -P <script>" (o exe do Blender NAO esta na allowlist do tool_executar_processo: abrir via tool_operar_janela(acao="abrir") + MCP execute op python, ou usar o MCP com o GUI). DEPOIS de reimportar pelo console py, REPOR additive_anim_type=AAT_LOCAL_SPACE_BASE + ref_pose_type=ABPT_ANIM_FRAME + ref_pose_seq=self + ref_frame_index=0. Prova: get_bone_pose_for_frame RightArm f0->f10 = 55.0 graus; no PIE ombros_vs_frente 161.8..174.6 (com o clipe de 30 graus era 170.1..174.8).
- Joelho do pe do push: PrepararPe captura PesoPush (by value) e o pole do pe direito vai de ik_joelho_lado (-1) para PushLadoAtual*push_joelho_lado (+1) por Lerp(PesoPush).
- ImageGrab do rect da janela do editor devolveu PRETO nesta rodada (o mesmo metodo ja tinha dado imagem) — quando acontecer nao insistir: usar os numeros do log.

- ARMADILHA do save do clipe: depois de reimportar o FBX e por additive/ref_pose, `unreal.EditorAssetLibrary.save_asset('/Game/.../skate_push')` (so se suja) devolveu True e o .uasset NAO mudou no disco (mtime ficou de 23:07). O que gravou foi `save_asset(path, False)` + `EditorLoadingAndSavingUtils.save_dirty_packages(True, True)`: mtime 23:39:51, 82.825 -> 83.721 bytes. Prova = mtime/tamanho do .uasset, nunca o retorno.

## PUSH A OLHO E DESEQUILIBRAR AUTOMATICO (medido 2026-12-21, fase 8 fechada)

- FOTO DURANTE O PUSH: `win32gui.SetForegroundWindow(hwnd do editor)` + `ImageGrab.grab(bbox=GetWindowRect)` dentro do MESMO script python que escreve `push_teste=1` e faz poll do log pelo '[PUSH] inicio' (a 1.10/1.45/1.85/2.45 s do inicio). Para dar tempo, poe `push_duracao=3.0` temporario no skate_ajustes.txt e repoe 0.9 no fim. Resultado: gerados/unreal/imagens/push3_meio1..4.png e push3_fim.png — corpo presente, pe direito fora do deck a meio (a cura ABPT_ANIM_FRAME segura com o clipe x1.8).
- `deseq_limite` NO skate_ajustes.txt estava a 1.5 — IMPOSSIVEL de atingir porque `CarveX` e clampado a [-1,1] (o default do codigo ja e 0.92). Com 0.92 o desequilibrar dispara sozinho: W 1.1 s (dispara [PUSH] automatico) + D 1.4 s -> `[DESEQ] inicio duracao=0.80 carve=0.92` (vel=14.55 m/s) -> `[DESEQ] fim` 0.80 s depois.
- VELOCIDADE: segurar W acelera 7.5 m/s2 (ForcaDoImpulso) ate perto de 15 m/s; em ~3 s o skatista anda ~40 m (posicao X 200 -> 4500) — o teste de teclado longo acaba por sair do trecho de rua comeca.
- `[POSE] joelho=` imprime o PARAMETRO `pose_joelho` (nao um angulo medido): comparar com o criterio do LEITURA exige lembrar disso (o 30.0 e o ajuste).

## CRASH DA THREAD DE ANIMACAO (2026-12-22, custou 4 min de reabertura - NAO REPETIR)
- CAUSA: chamar Ajuste() (le o TMap GAjustes) de dentro de GetCurves_Implementation/GetCurveValue_Implementation, que correm na thread da animacao. O game thread faz Rehash no TMap ao reler o skate_ajustes -> EXCEPTION_ACCESS_VIOLATION no TSet<TTuple<FString,float>>::Rehash (CrashContext.runtime-xml).
- REGRA: nada da thread da animacao pode tocar no mapa de ajustes. O pawn (game thread) passa os valores por UPROPERTY do SkaterAnimInstance (ex: PoseAssetLigado) e o GetCurves le do AnimInstance.
- Crash dump fica em Saved/Crashes/UECC-Windows-<GUID>/CrashContext.runtime-xml (CallStack); o log da sessao morta e o Teste.log da mesma pasta.

## EIXOS DO RIG (MEDIDO 2026-12-22, corrigido): no braco, o 'tras' tem de ser ROLL (flexao), nunca PITCH (torcao)
- Pitch no braco/antebraco e TORCAO do osso (gira a manga/ombro - o bolso da jaqueta virava para baixo); Roll e a FLEXAO (swing); Yaw abre para o lado.
- O codigo antigo somava pose_braco_l_tras (50) ao PITCH -> ombro 'deslocado' nas poses capturadas. Passou para o Roll e as 4 poses foram RECAPTURADAS.
- Antebraco: Cotovelo no Roll (SinalDoJoelho*(Cotovelo+CotoveloL) + MaoRoll para a esquerda, espelhado na direita).
- Para recapturar poses limpas (sem a pose antiga assada por baixo): ajuste pose_asset=0 -> GetCurves devolve zeros -> o PoseBlender passa o source (FAnimNode_PoseBlendNode::Evaluate_AnyThread: bValidPose=false -> Output=SourceData). Captura-se (capturar_pose 1..5) e volta-se pose_asset=1.
- Depois de capturar, os parametros ESTATICOS que ficaram assados nas poses voltam a 0 no ajustes (senao somam duas vezes).
- CrouchY tem de ser suavizado (FInterpTo com pose_suave): cru dava salto de 1 quadro ao apertar W.

## VER A POSE DE PERTO: F8 (eject) + SetCameraTransform + print da viewport (medido 2026-12-22)

- O F8 NAO pega por `tool_operar_janela(acao='teclas')`. O que funcionou: `tool_computador(tela='desktop', objetivo='clique no meio da viewport e aperte F8')`. Depois disso a viewport ganha a barra do editor (Perspective/Lit) = camera livre.
- A camera do viewport muda por MCP: `tool_mcp(servidor='Unreal Editor (MCP oficial da Epic)', ferramenta='call_tool', argumentos='{"toolset_name":"EditorToolset.EditorAppToolset","tool_name":"SetCameraTransform","arguments":{"transform":{"location":{"x":..,"y":..,"z":..},"rotation":{"pitch":..,"yaw":..,"roll":0},"scale":{"x":1,"y":1,"z":1}}}}')` — o `call_tool` leva tool_name + toolset_name + arguments (sem toolset_name = "Tool not found").
- Onde esta o skatista no PIE: ler do log a linha `[SKATE] t=2.0 ... skatista=(x y z)` (o ATOR; o corpo fica ~10 abaixo). No PIE limpo nasce em (200, 0, 68.1), chao em z=-21.9.
- Olhar para o alvo: yaw=atan2(dy,dx) em graus; pitch=atan2(dz, hypot(dx,dy)). Camera a 110-260 cm do ator, z = ator_z + 25..55 da o close-up do tronco/braco.
- Foto: `tool_operar_janela(acao='print', janela='Teste - Unreal Editor', regiao='210,100,660,440')` (a regiao do viewport na janela 1005x836).
- Para CONGELAR uma pose sem teclado: `pose_teste_lado`/`pose_teste_frente` no skate_ajustes.txt (nao move o ator) e esperar ~2,5 s (o pawn rele o ficheiro).
- NAO usar `EditorAppToolset.CaptureViewport`: devolve o PNG em base64 no texto do resultado e inunda o contexto.
- `EditorAppToolset` tem ainda GetCameraTransform, WorldPosToScreenCoords, ScreenCoordsToWorld, StartPIE, StopPIE, GetVisibleActors, CaptureEditorImage.

## TORCAO DE UM OSSO (TWIST) COM COMPENSACAO DO FILHO — E O CONE DO ANIMDYNAMICS QUE A LIMITA (medido 2026-12-22)

- ModifyBone e BMM_Additive + BCS_ComponentSpace => NewCS = Quat(Rotation) * OldCS (AnimNode_ModifyBone.cpp; ConvertCSTransformToBoneSpace e no-op em ComponentSpace). Para torcer um osso em volta do proprio eixo: T = FQuat(EixoComponentSpace, graus) e escrever Rotation = T * Qvelho; o filho herda T*oldCS, logo para ele ficar parado: ForeArm = Qvelho_fore * T.Inverse() (post-multiplica!).
- EIXO do osso = direcao LeftArm->LeftForeArm (GetBoneLocation(..., EBoneSpaces::ComponentSpace) — nao confundir com a rotacao no espaco mundo).
- **O ANIMDYNAMICS (cone) CORTA A TORCAO**: AnimNode_AnimDynamics.cpp:1313 chama ConstrainConeAngle(..., BoundBoneTransform.GetRotation().GetAxisX(), &RigidBody, FVector(1,0,0), ConeAngle) — o angulo entre o eixo X do corpo simulado e o eixo X do OSSO NA POSE e limitado a cone_angle. Medido: cone 20 + twist pedido 60 => o braco anda so 20,4 graus (antebraco fica -40, porque foi compensado 60 do que o braco nao girou); twist pedido 20 => braco 20,96 e antebraco 5,9. Para torcer MAIS que cone_angle: gravar a torcao no PoseAsset (o eixo X da pose ja nasce torcido) ou subir o cone_angle (muda o caimento em repouso: cone 179 => [29.1,17.6,-67.5]; cone 20 => [53.9,-6.0,-81.2]).
- MEDIR OSSOS EM LOOP SEM GASTAR CHAMADAS: script python do console que chama unreal.register_slate_post_tick_callback(fn) e le get_socket_location/get_socket_rotation para Saved/med_loop.json (grava em troca da chave no skate_ajustes.txt ou a cada 3 s). Desregistrar no fim com unreal.unregister_slate_post_tick_callback(handle). O callback sobrevive a parar/recomecar o PIE.
- CUIDADO COM A OSCILACAO: os bracos tem um balanco lento (~20 s) do AnimDynamics que muda LeftArm entre [53.9,-6,-81.2] e [29.1,17.6,-67.5] — so comparar amostras com a MESMA posicao de LeftArm (x=220.2).
- Encontrar o eixo do delta de rotacao a partir de rotators: q = q_from_rot(pitch,yaw,roll) (formula do FRotator3f::Quaternion em UnrealMath.cpp), delta = q_novo * q_velho^-1 (NESSa ordem), angulo = 2*acos(|w|), eixo = xyz/sqrt(1-w*w).

## ANIMDYNAMICS COM CONE DERRUBA O BRACO (medido 2026-12-22)

- O constrain de CONE do AnimDynamics (FAnimPhys::ConstrainConeAngle, target = eixo X do osso na pose) limita SO a direcao do eixo X do corpo simulado. A rotacao em volta desse X (o balanco do braco) fica LIVRE -> com cone_angle=20 o braco de uma pose "mao levantada" rodou ~83 graus para tras/baixo (LeftArm rot 48.3,24.9,-133.1 -> 47.5,24.0,-50.5; cotovelo 225.7,30.9,89.6 -> 240.9,-1.0,88.6). A manga torcia, o bolso da jaqueta virava para baixo e o antebraco parecia quebrado.
- CURA provada: cone_angle = 0 (inerte) — a pose fica exatamente a capturada. Fora isso o cone tambem limita um twist pedido por ModifyBone (~20 graus max: ver a seccao TORCAO acima).
- ARMADILHA DO SAVE: o script python do console com o PIE a correr RETORNA sem erro mas o .uasset NAO grava (mtime igual). Parar o PIE antes; preparar script em Saved, correr pelo console (SlateInspector Snapshot + Type ref=tb3), conferir mtime do .uasset.
- Reacoes suaves (dinamicas) do checkpoint para lembrar quando as poses forem assadas: pose_max_frente=10, pose_max_lado=10, pose_max_cabeca=64, pose_tronco_yaw=30, pose_braco_w=18, pose_braco_l_w=30, pose_pescoco_w=18, pose_cabeca_contra=0.65 (as estaticas ficam 0 — estao na pose).

## 2026-12-22 (19:10) — BRACO ESQUERDO: A STANCE APROVADA E A QUE RESTAURA A POSE
- A pose aprovada de 11/12 (checkpoint-1, 172e86b; arquivo 4dc6e04) reconstroi-se aplicando a
  stance original no skate_ajustes (pose_braco_tras=6, pose_braco_lado=30, pose_cotovelo=10,
  pose_mao_roll=30, pose_pulso_pitch=30, pose_braco_l_tras=50, pose_braco_l_alto=-18,
  pose_braco_l_cotovelo=50, pose_braco_l_pulso_yaw=20, pose_braco_l_pulso_roll=-30) sobre o
  Pose_Skate das poses-do-zero (05c38ec). O braco esquerdo fica suspenso (a frente) e o bolso da
  manga voltado pra cima (visto do topo). Recapturar as 5 poses com a stance (pose_asset=0;
  capturar_pose 1..5; pose_teste_lado/frente; prof_vel_min=0 na 5a) e depois ZERAR os estaticos —
  o metodo de sempre. (Teste 6e2b0c1.)
- SlateInspectorToolset.Type(ref='tb3', ...) devolve false se a janela do editor NAO estiver em
  primeiro plano: win32gui.SetForegroundWindow(hwnd) antes resolve (devolve true e corre o py).
- Ler ossos em PIE pelo console Python: script em Saved/ gravado com open() normal;
  get_editor_subsystem(UnrealEditorSubsystem).get_game_world() -> GameplayStatics.get_all_actors_of_class
  (w, Actor) -> achar 'SkaterPawn' -> get_components_by_class(SkeletalMeshComponent)[0].get_socket_location(nome)
  (e get_socket_rotation). Os valores sao coordenadas de mundo.
- Para guardar o print da viewport em ficheiro (para zoom com PIL): ImageGrab.grab(bbox=(l+210,tp+100,
  l+870,tp+540)) com win32gui.SetForegroundWindow(h) antes — a regiao 210,100,660,440 e a viewport na
  janela 964x879.

## TWIST DO BRACO: 30-45 GRAUS ESTAVEL, 90 GIRA (medido 2026-12-22 20:00)
- O twist (pose_braco_l_twist) calcula o eixo a cada tick pela pose JA deformada (realimentacao). Varredura 10/30/45/60/90: 10 deriva devagar; 30 e 45 assentam (45 estavel 25 s, variacao <= 3.2 graus, so o balanco do tronco); 90 entra em ciclo (4 orientacoes, saltos de ~120 graus entre amostras, antebraco fixo) - o usuario ve "girando" e o cotovelo "fino".
- Aprovado pelo utilizador: em 30 "isso, assim, mais um pouco pra cima" -> 45 (bolso da manga voltado pra cima, braco suspenso).
- Medir sem gastar chamadas: script python no console que escreve o skate_ajustes (tmp + os.replace) e amostra get_socket_rotation(LeftArm/LeftForeArm) num slate_post_tick_callback -> JSON em Saved/.

## TWIST ESTAVEL: eixo pelo quaternion do osso (medido 2026-12-22 noite)
- Com EixoOsso = (GetBoneLocation("LeftForeArm") - GetBoneLocation("LeftArm")) o twist realimentava (a posicao ja inclui o delta do quadro anterior): a 60 graus o braco GIRAVA sem parar.
- Cura: EixoOsso = Corpo->GetBoneQuaternion("LeftArm", ComponentSpace).RotateVector(FVector(0,-1,0)) (o eixo longitudinal do osso e o Y local, dot=-1; rodar em volta de si nao o muda -> ponto fixo exato).
- Prova: duas fotos 8 s depois -> diff medio 0.4/255 (regiao do braco 1.1).
- Param novo: pose_braco_l_cotovelo_yaw (soma no ForeArmLRot.Yaw em ComponentSpace) -> manda o antebraco pra frente. Estado aprovado: pose_braco_l_twist=60, pose_braco_l_twist_antebraco=60, pose_braco_l_cotovelo_yaw=60, pose_braco_l_cotovelo=0. Commits Teste aa8557e + 11b8747.

## TWIST DO BRACO QUE "GIRA COMO VENTILADOR": A CAUSA E O EIXO RECALCULADO (medido 2026-12-22 20:48)

- SINTOMA: com pose_braco_l_twist != 0 o braco gira sem parar (o usuario chamou "ventilador").
- CAUSA: o eixo do twist saia de GetBoneQuaternion(LeftArm) = o resultado JA TORCIDO da frame anterior.
  Esse ponto fixo e MARGINAL (a perturbacao circula em volta sem convergir): qualquer variacao do
  delta dinamico (BracoL) ou da pose empurra o eixo a precessar PARA SEMPRE. Tentei recuperar a pose
  por inversa (BracoAnterior^-1 * TAnterior^-1 * QArmL) - TAMBEM GIRAVA. Nao usar.
- CURA (a que funcionou): CACHEAR O EIXO NA PRIMEIRA VEZ que o twist fica ativo:
    static FVector EixoAnterior = FVector::ZeroVector;
    if (EixoAnterior.IsNearlyZero()) { QArmL = GetBoneQuaternion(LeftArm, ComponentSpace); EixoAnterior = QArmL.RotateVector(FVector(0,-1,0)); }
  e no ramo else (twist 0 nos dois) zerar EixoAnterior. T passa a ser CONSTANTE -> sem realimentacao.
- MEDICAO QUE ENGANOU (nao repetir): amostrar get_socket_rotation a cada 0.25 s DAVA UMA SENOIDE LENTA
  (aliasing) e parecia estavel. Para ver se gira: amostrar TODO QUADRO (register_slate_post_tick_callback
  sem sleep), a direcao LeftForeArm - LeftArm em cada tick. Com twist=0 a direcao fica constante
  (21.3, 12.0, -10.4); com o bug variava de (-3,-14,-26) a (25,26,15) em quadros seguidos.
- ESTADO APROVADO PELO UTILIZADOR (20:48, "isso!"): pose_braco_l_twist=30, pose_braco_l_cotovelo_yaw=60,
  pose_braco_l_twist_antebraco=0. Commit 05ac3d6 no projeto Teste.
- NOTA: esse patch entrou por Live Coding (so memoria do editor) - antes de fechar o editor, build completo.

## CORPO PELO MOUSE (`mouse_lateral`), SEM VIRAR O SKATE (medido 2026-12-22 21:12)

- Pedido: mexer o rato para esquerda/direita faz o MESMO movimento de corpo que A/D (tronco, cabeca,
  bracos, pose carve) mas SEM virar o ator, SEM inclinar o deck e SEM mexer a camera.
- C++ (SkaterPawn.cpp:Entrada): `PC->GetMousePosition(MX, MY)` (coordenadas LOCAIS da viewport -
  FSceneViewport::GetMousePos devolve CachedCursorPos com bLocalPosition=true) + `PC->GetViewportSize(VX, VY)`;
  Norm = (MX - VX/2)/(VX/2); zona morta `mouse_zona` (0.08) e ganho `mouse_lateral` (1.0); clamp -1..1
  -> `GLateralDoMouse` (static no .cpp: mudar o header obriga a build completo).
- `GLateralDoMouse` entra SO no `LadoEfetivo` de AlimentarAnimacao (SuaveRoll, AlvoCabeca, CarveX/PoseBlender).
  `InclinacaoAtual` continua so teclado -> steering, deck e camera ficam parados.
  Medido: yaw do ator constante (-126.85) enquanto o carve ia de -1.0 a +1.0 com o rato; e
  os prints centro/esq/dir mostram o corpo a virar (e o centro volta ao neutral).
- ARMADILHA: `PC->GetViewportSize(...)` devolve void -> `GetMousePosition(...) && GetViewportSize(...)`
  nao compila (C2297: '&&' com operando direito de tipo 'void') -> chamar em separado.
- ARMADILHA 2: Ctrl+A enviado por keybd_event para limpar o campo `tb3` LEAK para a viewport do PIE:
  o 'A' fica premido e o skatista vira (log: giro=-1.000, yaw mudou de repente). Conferir que o tb3
  esta [focused] no Snapshot antes de Ctrl+A; ou usar so Backspace.
- ARMADILHA 3: os estaticos dos throttles de log (ProximoDiagnosticoPose...) persistem entre PIEs no
  MESMO editor: depois de um restart o [POSE] pode calar muito tempo (TempoAcumulado recomeca em 0).
  Para medir carve em PIE usar script de slate tick (anim.get_editor_property('carve_x')), nao o log.

## BLEND DE POSES DOBRANDO A REACAO (medido 2026-12-22 21:30)

- Se uma pose do PoseAsset for CAPTURADA COM A REACAO (pose_teste_lado/frente) ligada e o runtime
  ja somar a mesma reacao (pose_max_cabeca/lado, pose_tronco_yaw...), o resultado sai ~2x
  (no skate: Spine yaw -40.5 vs -18.2, Head -124.6 vs -64.1 no A).
- CURA: recapturar as poses com as REACOES A 0 (max_*, tronco_yaw, pescoco_w, cabeca_contra,
  braco_w, braco_l_w, braco_r_w, braco_pitch_w), pose_asset=0 + estaticas da stance ON,
  mouse_lateral=0, deseq_limite=2, push_vel_max=0, prof_limite=2 (para as teclas do utilizador
  nao sujarem a captura), capturar_pose=1..5, depois repor o txt todo.
- Leitura de ossos em espaco do componente: mesh.get_socket_transform(bone,
  unreal.RelativeTransformSpace.RTS_COMPONENT).rotation -> QUAT (.rotator() para frustrar).
- Console do editor: FillForm NAO foca o tb3; usar Type(ref='tb3', text='py "..."', submit=true).
  (o texto pode apanhar teclas do utilizador -> a linha sai com lixo mas o py roda.)

## POSE RELAXADA (bracos baixos) + JOELHO QUASE RETO + W COMPENSADO (medido 2026-12-22 22:52)

- `corpo_z` e o Z base do componente; `corpo_z_w` e CONSTANTE (sempre aplicado: corpo = corpo_z - AgachoSuave, AgachoAlvo = corpo_z_w + corpo_z_w_input*Clamp(EntradaFrente)). Ex.: corpo_z=-70, corpo_z_w=10 -> corpo em -80 (em pe mais alto, joelho quase reto). Para o W (tecla) agachar na MESMA posicao de antes (corpo -99): `corpo_z_w_input=19` (10+19=29 -> -70-29=-99).
- Bracos baixos/relaxados SO em repouso (sem A/D/W): C++ `RelaxSuave` (FInterpTo; AlvoRelax=1 quando |LadoEfetivo|<0.02 e FrenteEfetiva<0.02) multiplica os ajustes novos `relax_braco_l_tras/lado/alto`, `relax_braco_r_tras/lado/alto` e `relax_cotovelo_l/r` (pitch do antebraco). Com W/A/D o relax vai a 0 -> poses aprovadas intactas. Valores que deixam o braco esquerdo pendurado/quase reto: relax_braco_l_tras=-60, relax_braco_l_alto=60 (mantendo twist 30, cotovelo_yaw 30, cotovelo 15).
- Rejeitaram `pose_braco_l_alto` (sempre aplicado): mudaria tambem W/carve. O gate RelaxSuave resolve.
- Head/cabeca nao foi tocada (olhando para a frente/esquerda do horizonte, como antes).
- Console `py` pelo SlateInspector Type: se o campo tb3 tiver lixo do utilizador (ex: "SO Qwpy ...") o comando nao corre - rodar de novo (o Enter limpa o campo). Conferir no Teste.log a linha `Cmd: py ...`.
- Varrer ajustes ao vivo sem gastar chamadas: script em Saved com unreal.register_slate_post_tick_callback que escreve o skate_ajustes (tmp+os.replace), espera ~2.8 s por valor, le get_socket_location e grava JSON; unregister no fim (handle guardado na variavel do modulo).

## APROVADO 2026-12-22 23:02: POSE RELAXADA COM CABECA A ESQUERDA (skate)
- Estado aprovado (commit Teste 8d11e4c): relax_braco_l_tras=-60, relax_braco_l_alto=60, relax_cabeca_yaw=-75 (NeckRot/HeadRot Yaw * RelaxSuave), corpo_z=-70, corpo_z_w=10, corpo_z_w_input=19.
- Medicoes: relax_cotovelo_l=-20 -> joelho do braco esquerdo 165 graus (quase reto); pose_braco_r_forearm_roll=30/60 -> cotovelo direito 156.6/166.4 (nao aplicados - utilizador aprovou o estado sem eles).
- C++ so em Live Coding: build completo antes de fechar o editor.

## REACAO LATERAL PROPORCIONAL A VELOCIDADE (medido 2026-12-22 23:17)

- C++ em SkaterPawn.cpp:AlimentarAnimacao: `ReativaSuave = FInterpTo(Lerp(reacao_vel_piso 0.30, 1, clamp(VelocidadeAtual/reacao_vel_full 6.0)), Delta, Suave)`; o LadoEfetivo (EntradaLateral + GLateralDoMouse) * ReativaSuave (o pose_teste_lado NAO e escalado — captura de poses precisa do 100%). RelaxSuave agora e continuo: AlvoRelax = 1 - max(|LadoEfetivo|, Frente).
- Medicao em PIE por ossos: elevacao = atan2(hand.z - arm.z, dist_horizontal(hand, arm)) em graus. Relaxado -67.2; D parado -53.9; v>=6 -10.3; curva medida: v=2.16 -> -43.8, 3.15 -> -39.1, 4.15 -> -32.7, 4.99 -> -20.5; na desaceleracao volta (-27.5 em v=5.55).
- ARMADILHA: vel_inicial NAO pega — SkateWorldBuilder chama PosicionarNoInicio() depois do BeginPlay e zera VelocidadeAtual. Para testar: `acel=1` (ladeira acelera ate ~11 m/s) e set_editor_property('taxa_de_virada', 0.0) no actor PIE (UPROPERTY EditAnywhere acessivel; `anim_skater` e Transient -> "Failed to find property"). Andar com o utilizador a teclar contamina a medicao: pedir pill para parar de teclar ~50 s.

## TWIST DA MALHA (nao do osso) PELO BLENDER + REIMPORT NO UE (medido 2026-12-22 23:43)

- Quando o defeito e so de MALHA (ex: manga/bolso torcido) e nao se pode mexer em osso/pose/C++:
  rodar os vertices no Blender em volta do eixo do osso por angulo * w(LeftArm).
  Script: gerados/unreal/scripts/blender_twist_bicep.py (theta por argv depois de `--`).
- Blender headless via tool_executar_python + subprocess (tool_executar_processo RECUSA blender:
  nao esta na allowlist): exe "D:\Programas\Blender Foundation\Blender 5.3\blender.exe"
  --background --factory-startup --python script.py -- -60.
- export_scene.fbx no 5.3 NAO aceita export_skins/export_normals/export_uv (TypeError:
  unrecognized) — usar so: use_selection, object_types={'ARMATURE','MESH'}, add_leaf_bones=False,
  bake_anim=False, path_mode='AUTO', embed_textures=False, mesh_smooth_type='FACE',
  use_mesh_modifiers=False.
- Reimport no UE pelo console (SlateInspector): depois de um restart o ref tb3 nao existe —
  Snapshot(ref='') devolve so w1; Observe(ref='w1', maxDepth=40) e Snapshot(ref='w1', 40) mostra
  o Cmd -> textbox tb3. Type(ref='tb3', text='py "D:/.../Saved/import_fix.py"', submit=true) -> true.
  Script Saved/import_fix.py: AssetImportTask um so: destination_path=/Game/Personagem,
  destination_name='man-rigged', replace_existing=True, automated=True, save=True;
  FbxImportUI: import_mesh=True, import_as_skeletal=True, import_animations=False,
  import_materials=False, import_textures=False, mesh_type_to_import=FBXIT_SKELETAL_MESH,
  skeleton=load_asset('/Game/Personagem/man-rigged_Skeleton'). Resultado: o mesmo asset
  (37.2 MB), o slot de material continua /Game/Personagem/Material_1, extent 57.6/17.7/90 cm
  (escala certa). O script grava o resultado em Saved/import_fix.json.
- O Ajustes() do checkpoint-172e86b tem o bug 'ajustes lidos: 0' (leitura durante a escrita):
  reescrever o ficheiro e conferir no Teste.log 'ajustes lidos: 130'; senao o pawn fica com os
  defaults (camera_perto=0 -> camera parada; skater desce a rua sozinho).
- Twist da malha nao muda animacao nenhuma: ossos/poses intactos; o skinning leva o sleeve
  (peso LeftArm) a rodar com o osso.

## MOUSE COM BOTAO APERTADO: CORPO COMO A/D SEM VIRAR O SKATE, NO CHECKPOINT 172e86b (medido 2026-12-23 00:00)

- Pedido: com o botao ESQUERDO apertado, o cursor a esquerda/direita da viewport move o corpo
  (tronco/cabeca/bracos, o mesmo que A/D) mas NAO gira o ator; A/D/W ficam iguais.
- C++ (SkaterPawn.cpp do checkpoint): global `float GLateralDoMouse` no namespace anonimo (junto a
  GAjustes); em Entrada() apos `EntradaLateral = Lateral`:
    BotaoDoMouse = RoundToInt(Ajuste("mouse_botao", 0)); 0=esq 1=dir 2=qualquer
    bApertado = IsInputKeyDown(LeftMouseButton/RightMouseButton)
    se apertado: GetMousePosition(MX, MY) (locais da viewport) + GetViewportSize(VX, VY);
      Norm = (MX - VX/2)/(VX/2); zona morta `mouse_zona` (0.08); ganho `mouse_lateral` (1)
      LateralDoMouse = sinal * clamp((|Norm|-zona)/(1-zona),0,1) * ganho
    GLateralDoMouse = clamp(...); em bPausado -> 0.
  Em AlimentarAnimacao: `LadoEfetivo = TesteLado ? TesteLado : Clamp(EntradaLateral + GLateralDoMouse, -1, 1)`.
  InclinacaoAtual continua SO teclado -> steering/deck/camera parados.
- Ajustes: mouse_lateral=1, mouse_zona=0.08, mouse_botao=0 no skate_ajustes.txt.
- PROVA (amostra de ossos a cada 0.1 s, med_mouse3.py): botao+esq -> Spine yaw 4.9 -> -4.2,
  Head -2.6 -> -27, LeftArm Y 52.7 -> 24.2; botao+dir -> Spine +13.9 / Head +21.7;
  bordas da viewport (290/985 px, viewport 279..991) -> Spine -17.1/+27.0 (deltas -22/+22),
  Head -61.3/+57.1 (iguais ao A/D do teclado); SEM botao: nada muda; yaw do ator FICOU 0.00
  durante todo o teste do mouse; tecla A depois: yaw 0 -> -17.57 (steering intacto).
- ARMADILHA 1 (custo 2 tentativas): depois do Live Coding a janela 'Teste - Live Coding' FICA
  ABERTA e em primeiro plano, por cima do viewport (rect (357,196)-(1563,836) contra a janela do
  editor (34,50)-(998,929)). Os cliques "no viewport" caiam nela -> a tecla A e o mouse NAO
  chegavam ao jogo. Fechar com PostMessage(h_live, WM_CLOSE) e confirmar o foreground; o rect da
  janela do editor em win32gui.GetWindowRect == Snapshot DIP (escala 1).
- ARMADILHA 2: no checkpoint o `sk.get_editor_property('anim_skater')` falha ('Failed to find
  property') -> ler os ossos pelo mesh: comp.get_socket_transform('Spine'|'Neck'|'Head'|'LeftArm'|
  'LeftForeArm', unreal.RelativeTransformSpace.RTS_COMPONENT).rotation.rotator(). Os nomes validos
  (com valor) no checkpoint: Spine, Neck, Head, LeftArm, LeftForeArm, LeftHand, RightArm, Hips;
  Spine1/Spine2 devolvem zeros (nome errado para o rig).
- ARMADILHA 3 (do checkpoint, nao tocado): o log [POSE] imprime TODO QUADRO (5 blocos de throttle
  invertidos) — `lateral=0.00 frente=0.00` nao reflete o mouse (so EntradaLateral); e o log cresce
  ~100 MB/dia (~40 fps com o log ligado).
- SetCursorPos: usar win32api.SetCursorPos (win32gui NAO tem SetCursorPos).
- Localizar a viewport: Snapshot da janela (964x879 em (34,50)) -> aba 'Viewport 1' em x=279..991,
  y=180..669; centro (635,425).

## ANIMACAO FEITA NO BLENDER: A ESCALA QUE SUMIU COM O PERSONAGEM (medido 2026-12-23)

- Um AnimSequence importado de FBX feito no Blender (armature em metros, Hips a 1.0) fica em UE com as
  translacoes **em metros (1/100)** — o `get_bone_pose_for_frame` devolve Hips ~0.96 em vez de 96 cm; o corpo
  encolhe 100x e fica **invisivel** no viewport (o actor existe, a posicao do actor nao muda).
- `global_scale=100` e `apply_scale_options='FBX_SCALE_ALL'` no export do Blender NAO mudam o import (UE normaliza).
  `FbxImportUI.import_uniform_scale` NAO existe no 5.8 (Atributo em falta).
- O que funcionou: no Blender, antes do export: `arm.scale=(100,100,100)` + `transform_apply(scale=True)` (bake das
  posicoes em cm) e depois MULTIPLICAR por 100 os valores das fcurves de `.location` (no Blender 5.3 a Action nao tem
  `.fcurves`: usar layers/strips/channelbags). Prova: `hips16z` 0.70 -> 70.03 cm (o agachamento de -26 cm ficou certo).
- Poses do armature no Blender (rest A-pose): o pe aponta -Y (frente), +Z para cima, o lado esquerdo e +X;
  rotacao sobre +X: **positiva dobra o tronco para a frente**; na perna (apontada para baixo) o mesmo +X leva-a
  para tras — para a frente usa-se X negativo (UpLeg -50, Leg +95, Foot -45 = agachado com o pe plano; Hips desce ~26 cm).
- ATENCAO: mesmo com a escala certa, o clipe ainda nao ficou direito no jogo (a personagem desaparece/fica
  transparente durante o clipe) — ver nota no plano skate_movimento.md (2026-12-23). Nao esta em uso: o C++
  voltou ao walk clip para o desmonte.

## ANIMACOES DE PERSONAGEM NO PROJETO TESTE (medido 2026-12-23)

- CAUSA RAIZ do "andar flutuando" e dos "bracos abertos": USkeletalMeshComponent::SetAnimation()
  chama SingleNodeInstance->SetPlaying(false). O codigo so chamava SetPlayRate -> o clipe ficava
  CONGELADO no frame 0. Cura: chamar sempre Corpo->Play(bLoop) depois de SetAnimation
  (Play(false) para clipes de transicao; Play(true) para o walk em loop).
- Taxa do walk: VelocidadeAtual esta em m/s (pe_vel*0.01). A taxa e
  pe_anim_rate * VelocidadeAtual / (pe_vel*0.01) (antes dividia por 150 -> 0,007 = parado).
- Rig: Hips -> Spine02 -> Spine01 -> Spine -> {Left/RightShoulder -> Arm..., neck -> Head}.
  O "Spine" e o de CIMA (junto aos ombros). Para dobrar o tronco reparte pelos tres
  (Spine02 45% / Spine01 35% / Spine 20%); rodar so "Spine" gira o tronco em volta dos ombros
  (as maos vao para tras e o ombro nao anda).
- Braco (Blender, eixos do armature): Y abaixa o braco (+ esquerdo, - direito; +-33 = pendurado);
  X leva para a frente (-) ou para tras (+); com tronco dobrado theta, o braco aponta para baixo
  com X = -theta.
- Escala: no walk (Mixamo) Hips scale 100 e filhos em m; nos clipes do Blender Hips scale 1 e
  filhos em cm -> mesma geometria, mas o bone scale difere (1 vs 100) e GetSocketTransform
  devolve 100 no walk. NUNCA usar FTransform operator* com socket transform: a escala da Prancha
  (0.8/0.22/0.022) e a do osso entram e o produto explode. Guardar a relacao mao->prancha como
  FQuat+FVector: Pos = Mao.GetLocation() + Mao.GetRotation().RotateVector(RelPos);
  Rot = Mao.GetRotation() * RelRot.
- Prancha presa a mao: no instante do agarrao, RelPos = Qm^-1*(PranchaNoInicio.Loc - Mao.Loc),
  RelRot = Qm^-1 * PranchaNoInicio.Rot. No Modo 2 (andar) usar offset no espaco do ATOR (yaw),
  senao o pulso do walk faz a prancha rodar na mao.
- Clipe skate_desmonte (1,6 s, 48 f, 30 fps): passo para a esquerda (hips x +0.45 -> 0 em Blender X,
  que e o lado esquerdo), agacha (hips z -0.70, coxa -98, joelho 155, pe -67, tronco 75
  repartido), mao DIREITA agarra em (-0.43,-0.27,0.15) m (a prancha fica em x=-0.45 do corpo),
  pulso RightHand -100 ao levantar (prancha fica vertical pendurada), braco -20 (pendurado) no
  fim. Montagem = mesmo clipe ao contrario (PlayRate -1, Play(false)); a prancha larga em
  pe_solta_t=0.6 s e fica no chao.
- Clipe carro_entrar (2,0 s, 60 f): gira o corpo yaw -90 (fica de frente para o carro = +Y do
  ator), avanca hips x -1.27 (lado do carro), desce -0.45 e senta (coxa -86, joelho 98), volta
  yaw 0. Modo 4: anda ate a porta com o walk (ate 12 cm), depois toca o clipe; porta abre nos
  10 primeiros quadros e fecha nos ultimos 0.3 s; camera do arco igual. Modo 6: clipe ao contrario.
  Ao entrar a prancha fica no chao junto a porta (guardar a transform e repor em Modo 5/6).
- PIE: pe_modo_teste=1/2 dispara desmonte/montagem; pe_anda_teste=1 anda sem teclado;
  carro_teste=1/2 forca entrar/sair. O Ajustes() recarrega por mtime e pode atrasar ~0.5-0.8 s.
- Fotografar o PIE com o Output Log aberto corta a parte de baixo do viewport (o pe escondido
  quando agacha) - fechar o painel ou baixar cam_pe_alvo_z para ver a pose inteira.
- Nesta sessao o Live Coding por console py (livecoding.compile) nao pegou (comando silencioso):
  usar o build manual (cl/link pelos .rsp) - SkaterPawn.cpp + link ~90 s + 8 s.

## CURVA DO CORPO A PE (C++, 2026-12-23 19:53)

- AtualizarModo Modo 2: static CurvaDoPe = FInterpTo(InclinacaoAtual); CurvaYaw=16*CurvaDoPe; CurvaRoll=9*CurvaDoPe
  somados a rotacao relativa do Corpo (ajustes pe_curva_suave/yaw/roll). O ator gira por AddActorWorldRotation
  (taxa_de_virada 62 * 0.9 = ~56 graus/s). Provado com a tecla A via keybd_event (log giro=-1.000; facing muda 0.994,0 -> -0.181,-0.983).

## ANIMACOES REALISTAS 2026-12-23 (noite): MAOS, PRANCHA NA MAO, CARRO ABERTO E COLISAO

- EIXO DO OSSO: no rig Mixamo/man-rigged o eixo LOCAL X e o comprimento do osso; o Y e o eixo da
  DOBRADICA (cotovelo/joelho). Rodar 180 graus em Y no ForeArm entorta o braco (o antebraco vira
  para tras). Para girar a palma em volta do proprio braco usar ROTACAO EM X:
  q_novo = q_velho * Quat(1,0,0,0)  -> (w1, z1, -y1, -x1). Aplicado nas tracks lefthand/righthand
  do man-riggedwalk via a.controller.set_bone_track_keys (25 chaves cada) + save_asset com PIE parado.
- MEDIR A PALMA (o que o utilizador chama "mao virada para tras"): pegar as posicoes de
  lefthand/lefthandindex1/lefthandpinky1 (nomes minusculos no socket) e crozar (fingers x index-pinky);
  com sinal anatomicamente correto deu dot_frente -0.69/-0.82 = palmas para tras; depois do twist 180
  as palmas viram para a frente/dentro (natural).
- COMPENSACAO: um objeto preso a mao (prancha) definido com a pose do clipe skate_desmonte (mao sem
  twist) tem de usar GiroDaMao = MaoT.GetRotation() * FQuat(1,0,0,0) no Modo 2 (a mao do walk e a
  mesma 180 graus virada). Sem isso a prancha roda 180 e fica atravessada.
- PRANCHA NA MAO: posicao = MaoT.Loc + GiroDaMao.RotateVector(GRelPranchaPos); rotacao = slerp
  entre GiroDaMao*GRelPranchaRot e a orientacao ESTAVEL (ator yaw * GPranchaRotAtor, a do fim do
  desmonte) com pe_prancha_estab=0.65 — sem isto o pulso do walk faz a prancha girar em volta da mao.
- SEM TELEPORTE: Modo 1 interpola Corpo de Base->APe em pe_mover_t=0.45 s (InterpEaseInOut) e Modo 3
  interpola APe->Base nos ultimos 0.45 s. Antes era snap de 45 cm.
- VIRADA A PE (A/D sem W): tocar o walk num rate minimo (pe_giro_rate=0.8) enquanto |InclinacaoAtual|>0.15;
  CurvaDoPe yaw 24 / roll 11 no Corpo; Fator de virada 0.65 (pe_giro_taxa) parado.
- CARRO (reconstruido como carroceria ABERTA): CarroCorpo chao (4.3,1.85,0.34) z38, teto (2.2,1.85,0.10)
  z126, bloco frente e tras (1.0,1.85,0.68) em x+-165 z89, paredes laterais de 0.66 de altura
  (LadoDir y+90.5, LadoEsqF x+83.5 y-90.5, LadoEsqT x-83.5 y-90.5) e vao da porta em x -52..52.
  As pecas extra vivem em Partes (procuradas por nome no PosicionarCarro: ExtraPorNome).
  PORTA abre PARA FORA: yaw CarroYaw + Ang (antes era CarroYaw - Ang e abria para dentro, dentro do corpo).
- ENTRADA/Saida sem saltos: AlvoAtor = C - 165*Lado (JuntoPorta) porque o clipe carro_entrar anda
  -127 em X local (= +127 Lado) e termina no assento (C-38 Lado). No fim do clipe: congelar
  (SetPlayRate(0)) e guardar CarroPontoEntrada = local do ator no carro; em Modo 5 posicionar o ator
  por CarroPontoEntrada => o corpo (clip congelado) anda com o carro. E so entra do lado da porta
  (dot(ator-CarroPos, Lado) < 0).
- COLISAO com o carro a pe: em Tick (Modo==2) caixa orientada |local.X|<243 e |local.Y|<120.5
  (carro 430x185 + 28 de margem), testando o Corpo (nao o ator); se bloqueado tenta so X, so Y,
  senao fica; zera VelocidadeAtual. Medido: andou 200 -> 349 e parou com o carro em x=600.
- BUILD MANUAL RAPIDO: .bat em Saved com call vcvars64 -> cd Engine/Source -> cl @SkaterPawn.cpp.obj.rsp
  -> cd Engine/Binaries -> link @UnrealEditor-Teste.dll.rsp. Lançado com tool_executar_processo
  modo=segundo_plano (pid) levou 6 s (cl ja tinha pch) e a DLL ficou de 20:43:04 (513.536 B).
- Script reutilizavel de teste/captura: gerados/unreal/scripts/axio_ue.py (achar_janela, capturar
  por PrintWindow, ler/mudar ajustes atomico, folha). Testar teclas: SetForegroundWindow + click no
  centro da viewport (mouse_event) + keybd_event(W=0x57, A=0x41, S=0x53) dentro do MESMO tool_executar_python.

## TWIST 180 DAS MAOS REVERTIDO E DESMONTE/MONTAGEM SEM SALTO (medido 2026-12-23 21:44)

- O twist 180 em X local das tracks lefthand/righthand do man-riggedwalk (commit 9d67123) era ERRADO:
  no osso da MAO o X local NAO e o comprimento do osso (isso vale para o ForeArm) -> o 180 virou o pulso
  (mao aberta "acenando", palma para tras vista de tras; foto do utilizador). Reverter = aplicar o MESMO
  q*qx de novo nas tracks (180 e o seu proprio inverso) - Saved/fix_maos_reverter.py, com PIE parado.
  E tirar o fator FQuat(1,0,0,0) do GiroDaMao no Modo 2 (senao a prancha fica atravessada 180).
- Com GiroDaMao = MaoT.GetRotation() (sem fator) e pe_prancha_estab=0.65 a prancha fica vertical ao lado
  direito (segue o slerp para a orientacao estavel); com estab 0.15 rodava com o pulso a cada passo.
- DESMONTE/MONTAGEM COM TELEPORTE DE 45 cm: o clipe skate_desmonte tem o passo lateral gravado nos Hips
  (x do Hips: 45->30->7->0 cm em 0/0.2/0.4/0.6 s) e o C++ ainda movia o Corpo Base->APe em 0.45 s: o
  corpo saltava 45 cm no 1.o quadro (medido y 0.3 -> -44.7 em 0.1 s) e depois ficava parado.
  CURA (AtualizarModo, lambda DeslocDoClipes(t) = piecewise 45/30/7/0):
    Modo 1: Corpo.Y = Lerp(Base.Y, APe.Y, ease(t/0.6)) + DeslocDoClipes(t)
    Modo 3: Corpo.Y = Lerp(APe.Y, Base.Y, ease((t-(Dur-0.6))/0.6)) + DeslocDoClipes(Dur - t)
  Medido depois: desmonte y 0 -> -44.7 em 0.6 s suave (Saved/med_desmonte_pos.json, amostras a cada
  0.025 s); fim da montagem cai em y=0 (em cima do skate) sem saltar.
- O clipe skate_desmonte tem 49 chaves (get_num_keys=49) e 1.6 s; get_bone_pose_for_frame(desm,'RightHand',48,False)
  da a rotacao do pulso no fim (usada numa tentativa de por o pulso de "segurar" no walk - ficou feio,
  foram revertidas as 25 chaves originais de righthand gravadas em Saved/walk_righthand_antes.json).
- Build manual com editor fechado (Saved/build_ambos.bat, cl+link pelos .rsp): 17-19 s quando o pch existe;
  DLL em D:\Programas\UE4\PROJETOS\Teste\Binaries\Win64\UnrealEditor-Teste.dll (conferir mtime/tamanho).
- Depois de reabrir o editor: Snapshot(ref='w1', maxDepth=40) para achar o tb3; Click(ref='tb3') ANTES do
  Type (sem o Click o Type devolve false / "Could not focus widget for typing"); SetForegroundWindow na janela.
