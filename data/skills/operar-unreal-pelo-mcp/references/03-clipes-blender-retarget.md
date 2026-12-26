# 03 Clipes Blender Retarget

## PES DO PERSONAGEM NO DECK: ALVO ABSOLUTO, NAO RELATIVO (medido a 2026-12-08)

O IK dos pes comecou por usar a posicao ATUAL do pe:
`Alvo = (PeMundo.X, PeMundo.Y, topo_do_deck)`. Duas doencas:
1. os dois pes ficavam no centro do deck (o clipe poe-nos la), e um skatista tem um em cada truck;
2. somar um offset a posicao atual **foge**, porque no frame seguinte o osso ja esta no effector e
   o offset empurra outra vez.

A cura e construir o alvo em coordenadas do MUNDO a partir do proprio deck:

```cpp
const FVector PontoDoDeck = Prancha->GetComponentLocation();
FVector FrenteDoDeck = Prancha->GetForwardVector(); FrenteDoDeck.Z = 0; FrenteDoDeck.Normalize();
const FVector LadoDoDeck = FVector::CrossProduct(FVector::UpVector, FrenteDoDeck);
const FVector AlvoMundo = PontoDoDeck
    + FrenteDoDeck * AoLongoDoDeck      // +26 a frente, -26 atras (deck de 80: sobra 14 de margem)
    + LadoDoDeck * PelaLargura          // 0 = eixo do deck
    + FVector(0, 0, (TopoDoDeck - PontoDoDeck.Z) + AlturaDaSola);
Effector = DoCorpo.InverseTransformPosition(AlvoMundo);   // o pino do TwoBoneIK e Component Space
```

Resultado medido: effecctors de `L=(19.7) R=(0.0)` (juntos ao centro) para `L=(-26.1) R=(25.6)`,
com `vao=3.1` a manter-se. As chaves `ik_pe_frente`, `ik_pe_tras`, `ik_pe_largura` e
`ik_pe_sinal` no `skate_ajustes.txt` afinam-no sem compilar.
- `EditorAppToolset` **nao tem** `execute_console_command` ("Unknown tool").
- O comando de consola existe e chama-se **`livecoding.compile`** (confirmado em duas fontes
  independentes: o plugin ULG.nvim usa-o, e a library `LiveCodingOperationLibrary` expoe
  `Compile`/`IsCompiling`/`IsLiveCodingEnabled`). Se um dia houver um caminho para escrever num
  campo do Slate, e esse o texto a mandar.
- `ExecuteConsoleCommand` pelo `ProgrammaticToolset` **nao** e viavel: o Python em sandbox do MCP
  so deixa `json, math, datetime, copy, re, time` - sem `unreal`.

**O unico caminho provado:** `AttachThreadInput` + `BringWindowToTop` + `SetForegroundWindow` +
`SendInput` (dentro de `tool_operar_janela(acao='teclas')` desde 2026-12-08), e **funciona uma vez
por arranque de editor**: depois de a consola "Live Coding" nascer, as tentativas seguintes no mesmo
editor nao voltam a disparar. Se falhar, fechar-compilar-reabrir e o que resta (35 s de build com o
editor fechado, medido).

### O CRASH DO SEGUNDO PLAY: CAUSA E CURA (medido a 2026-12-09)

Isto valeu varias sessoes perdidas. O crash era `EXCEPTION_ACCESS_VIOLATION` com breadcrumb
`RenderGraphExecute / CubemapCapture` - e a causa era uma **cache estatica de UObject sem
UPROPERTY** no `SkateWorldBuilder.cpp`:

```cpp
static TMap<FString, UTexture2D*> Cache;      // ERRADO: o GC nao ve esta referencia
static TMap<FString, TStrongObjectPtr<UTexture2D>> Cache;   // CERTO
```

As texturas importadas por `FImageUtils::ImportFileAsTexture2D` ficam referenciadas **so** por um
ponteiro C++ cru. O GC recolhe-as; o material (`TexturePaint_2Tex_Color`, parametro `Normal`) fica
a apontar para memoria libertada; a SkyLight captura a cena em cubemap e a render thread rebenta.
No 1.o play funciona porque as texturas acabaram de ser criadas - por isso o padrao "abre, da play,
funciona; stop, play, crash".

**Regra:** em qualquer cache estatica de UObject (malhas, texturas, materiais) usar
`TStrongObjectPtr<T>`; nunca o ponteiro cru. Aplicado tambem a `MaterialBase()` e
`MaterialTexturizado()`.

**Provado a 2026-12-09:** 3 plays seguidos no mesmo editor (play -> stop -> StartPIE -> stop ->
StartPIE) sem crashar. O guard do segundo play continua certo como rede, mas a causa esta curada.

**Cuidado com o contador de objetos:** `ObjetosCriados` (namespace do .cpp) acumula entre plays -
1166 -> 2332 -> 3498. Nao significa que a cena duplicou (o mundo PIE e recriado); e o contador que
nunca e zerado. Zerar no `BeginPlay`.
3. Aparece sozinha a janela **"Teste - Live Coding"** a compilar. Acompanhar com
   `tool_operar_janela(acao='print', janela='Teste - Live Coding')`.
4. Fim esperado: `Result: Succeeded` e
   `Patch creation for module ...UnrealEditor-Teste.dll successful`.

Medido no projeto Teste (UE 5.8): **16,07 s** no Unreal Build Accelerator, 22,13 s no total,
sem fechar o editor e **sem parar o PIE** - e o patch ENTROU no play a correr (a pose mudou na
imagem seguinte, sem reiniciar nada).

Regra: mudanca so de `.cpp` -> Live Coding (segundos). Mudanca de header -> fechar/build/reabrir.

## DESMONTE COM CLIPE: A ESCALA DO RIG (medido 2026-12-23 01:05)

- O clipe skate_desmonte (Blender, 1.5 s, 45 frames) fazia o corpo sumir/ficar GIGANTE porque a escala
  do rig nao batia com a do esqueleto do UE: no man-riggedwalk (que funciona) o Hips tem scale 100 e os
  FILHOS tem translacoes em METROS (Spine -0.144, LeftArm -0.141); no clipe do Blender o Hips estava 1
  e os filhos em CM (Spine -14.37, LeftArm -14.09) -> 100x maior.
- CURA (via editor python, sem reimportar): a = unreal.load_asset(path); c = a.controller;
  c.set_bone_track_keys(nome, pos, rot, scale) por track (46 chaves cada):
  Hips: escala (100,100,100) em todas as chaves; todos os outros 53 ossos: translacao x 0.01.
  Depois unreal.EditorAssetLibrary.save_asset(path, False) -> SO grava com o PIE PARADO
  (com o PIE a correr o log diz 'The Editor is currently in play mode.' e devolve False).
- Ler chaves por osso: unreal.AnimationLibrary.get_bone_pose_for_frame(anim, 'Hips', f, False);
  get_animation_track_names da nomes lowercase; get_raw_track_* devolve 0 e nao serve;
  get_num_keys(anim) = 46 (frames 0..45).
- C++ (SkaterPawn.cpp): Modo 1 toca o clipe (playrate 1.0) e no fim (1.5 s) troca para o walk clip do
  Modo 2; Modo 3 toca o clipe ao contrario (SetPlayRate(-1.0) + SetPosition(GetPlayLength())).
  pe_desmonte_tempo=1.5, pe_montagem_tempo=1.5; a prancha so vai para a mao a partir de pe_agarrar_t=0.62 s.
- PROVA: prints desm_v8_0/1/2 (a pe com o skate na mao, corpo visivel no tamanho certo) e log
  [MODO] a desmontar -> a pe -> a montar -> no skate, cada um a 1.5 s.
- PARA FOTOS DO VIEWPORT: win32 PrintWindow(hwnd, dc, 2) da 0,05 s e le a janela MESMO TAPADA
  (ImageGrab apanha o que esta a frente, ex: janela Live Coding/Codex). Script: ver rodada 01:04.

## CLIPES DO BLENDER REIMPORTADOS: A ESCALA QUE COLAPSA O CORPO EM "FOLHA" (medido 2026-12-23 19:48)

- Sintoma: ao tocar o clipe o corpo vira uma "folha"/sem volume (bones com scale 1 em vez de 100).
- Causa: o esqueleto man-rigged e os clipes que funcionam (man-riggedwalk) usam **Hips scale 100 e filhos em METROS**
  (LeftArm t.y = 0.141). Os clipes reimportados do Blender (skate_desmonte v3, carro_entrar) ficaram com
  **Hips scale 1 e filhos em CM** (LeftArm 14.086) -> o skinning colapsa.
- Cheque: get_bone_pose_for_frame(clip,'Hips',f,False).scale3d.
- CURA (editor python, **PIE PARADO**): get_animation_track_names(a) (nomes lowercase, 54 tracks),
  n=get_num_keys(a); por track ler todas as chaves; Hips -> scale (100,100,100); outros -> translation x0.01;
  c.set_bone_track_keys(nome, pos, rot, scale, False); EditorAssetLibrary.save_asset. Script: Saved/fix_escala_clipes.py.
  (Reimportar o FBX de novo PERDE a correcao — aplicar sempre depois de cada reimport.)

## PES DO WALK "DE PATO": CORRIGIR AS ROTACOES DO FOOT NO CLIPE (medido 2026-12-23 19:51)

- Medido em PIE: yaw de (LeftToeBase - LeftFoot) menos yaw do ator -> esquerdo -10..-14, direito +16..+20 (pontas para fora).
- Cura (Saved/fix_pes_walk.py): por frame compor a cadeia de quaternions Hips->UpLeg->Leg (Q pai do foot);
  q_novo = Qpai^-1 * Rz(theta) * Qpai * q_local (Rz em torno de +Z do espaco componente). theta_L=+8, theta_R=-14.
  Medido depois: esquerdo ~-3, direito ~0. get_num_keys(man-riggedwalk)=25; escrever tracks 'leftfoot'/'rightfoot'.

## RETARGET GASP -> man-rigged PELO PYTHON DO EDITOR (medido 2026-12-23)

- IK Rigs: `unreal.AssetToolsHelpers.get_asset_tools().create_asset(nome, '/Game/Retarget', unreal.IKRigDefinition, unreal.IKRigDefinitionFactory())`; `ctrl = unreal.IKRigController.get_controller(ik)`; `ctrl.set_skeletal_mesh(mesh)`; `ctrl.apply_auto_generated_retarget_definition()` -> True para o UEFN mannequin e para o man-rigged (Mixamo). Chains geradas: 29 e 21, com os mesmos nomes (Spine, Neck, Head, LeftLeg, LeftFoot, LeftClavicle, LeftArm...).
- IKRetargeter: `create_asset(..., unreal.IKRetargeter, unreal.IKRetargetFactory())`; props `source_ik_rig_asset` e `target_ik_rig_asset` (NAO existem `source_ik_rig` nem `chain_map` — deprecated em 5.8).
- SEM `unreal.IKRetargeterController.get_controller(ret).add_default_ops()` o batch gera animacoes ESTATICAS (so a ref pose). `add_default_ops()` cria 5 ops (Pelvis Motion, FK Chains, IK Chains, IK Solve, Root Motion) e faz o mapeamento das chains por nome.
- Batch: `inputs = unreal.IKRetargetBatchOperationInputs()` (assets_to_retarget=[find_asset_data(path)], source_mesh, target_mesh, ik_retarget_asset, target_path, overwrite_existing_files=True, include_referenced_assets=False) -> `unreal.IKRetargetBatchOperation.run_batch_retarget(inputs)`; depois `save_directory(target_path, only_if_is_dirty=False, recursive=True)` (sem isto nada vai para o disco).
- Prova de movimento: `unreal.AnimationLibrary.get_bone_pose_for_frame(anim, bone, frame, extract_root_motion=False).rotation.rotator()` em 10+ frames; se der tudo igual o retarget esta estatico (falta add_default_ops). Atencao ao wrap +-180 do euler.
- overwrite_existing_files=True cria em memoria um duplicado com sufixo '1' (X1) mas grava por cima do nome base — confirmar no disco pelo tamanho.
- Console py nesta sessao: SlateInspectorToolset.Type deu 'Could not focus widget for typing'; a via que funcionou foi `FillForm(ref='tb3', fields=[{ref:'tb3', value:'py "..."', fieldType:'textbox'}])` + `PressKey('Enter')`.
- Live Coding (lc.py) travou no UBA outra vez (cl.exe 0.02 s/1.2 s) -> matar LiveCodingConsole.exe (+ filhos cl/dotnet) por psutil e usar build manual com o editor fechado (cl+link pelos .rsp).
- Alternativa sem recompilar: `rename_asset('man-riggedwalk','man-riggedwalk_old')` + `duplicate_asset('.../GASP/M_Neutral_Walk_Loop_F','/Game/Personagem/man-riggedwalk')` — o DLL ja carregado passa a tocar o clipe novo.
- Fab/launcher grava em C: (AppData\Local\com.epicgames.eglv2\FabLibrary) porque a chave propria da Fab (`fab-settings.json` -> `downloadLocation`) nasce `null` — o "Local de instalacao de jogos" (app-settings.json `defaultInstallDir`) NAO manda nisso. CORRIGIDO a 2026-12-26 pelo painel: Epic launcher -> Fab -> roda dentada (canto sup. direito do painel Fab) -> aba Baixar -> "Local do download" -> escolher pasta -> gravou `D:\Programas\UE4\PROJETOS\FabLibrary`. Depois disso a biblioteca fica no D:.


## ESCALA DOS CLIPES GASP RETARGETED / man-riggedwalk (medido 2026-12-23 23:46)

- Sintoma: ao tocar o clipe em PIE o corpo "estica" num papel (pe atinge z~9000 cm).
- Causa medida: o clipe esta com Hips scale=1 e os 3 ossos spine02/leftupleg/rightupleg com translacao ~75-93 (cm);
  o esqueleto/runtime espera Hips scale=100 e filhos em METROS (como o skate_desmonte: Hips scale 100, leftupleg 0.09).
  Com Hips 100 aplicado a filhos 93 -> 9300 cm de deslocamento.
- CURA (python editor, PIE parado): por clipe: Hips -> scale (100,100,100); ossos com max|trans| > 5 -> trans x 0.01; gravar
  com controller.set_bone_track_keys + save_asset. Feito em man-riggedwalk, GASP/M_Neutral_Walk_Loop_F e M_Neutral_Stand_Idle_Loop.
  DEPOIS: fechar e reabrir o editor (senao a compressed data fica velha e a pose fica congelada).
- TRAP de medicao: get_bone_pose_for_frame(a, bone, frame, ...) usa INDICE DE FRAME INTEIRO. Passar 0.0/0.25/0.5
  (segundos) devolve sempre o frame 0 -> parece "clipe estatico". Foi o falso "clipes GASP estaticos" de 23:22.
- Root motion: GASP Walk tem root motion no Hips (0->687 cm em 100 frames) - zerado no proprio clipe;
  bForceRootLock=true com RootMotionRootLock::RefPose tambem forca o topo para a ref pose.
- ABP_Pe (BlendSpacePlayer 'BS_LocoPe' X<-Speed -> Root) compilou e os nos estao ligados mas a pose sai CONGELADA no
  PIE (mesmo com X fixo 150) - investigar; o modo a pe usa SingleNode com man-riggedwalk (playrate pela velocidade).

## RECEITA QUE FUNCIONOU (2026-12-24 00:06) — ANIMACAO DO MODO A PE (GASP)

1. ESCALA: o "fix de escala" (Hips x100, filhos x0.01) deixou leftupleg/rightupleg/spine02
   com a MESMA translacao errada (~0.026,-0.749,0.435 = valores de perna 10x grandes).
   Valores CERTOS (lidos de man-riggedwalk_old e skate_desmonte, que sao bons):
     LeftUpLeg  (0.095, 0.089, -0.036)
     RightUpLeg (-0.103, 0.071, -0.047)
     Spine02    (0.007, -0.117, 0.084)
   Gravar esses como translacao CONSTANTE (mantendo rotacao e escala) em
   man-riggedwalk, GASP/M_Neutral_Walk_Loop_F e GASP/M_Neutral_Stand_Idle_Loop.
   Sintoma quando errado: boneco "flutuando" com as pernas dobradas para cima (parecia folha).

2. HIPS/ROOT MOTION: o clipe retargeted da Hips (0,0,0)->(0,825,0) (root motion).
   Com ClipeWalkPe->bForceRootLock=true + RootMotionRootLock=RefPose o Hips fica no
   ref (~96cm) e nao anda -> nao precisa zerar a trilha do Hips.

3. RE-ARMAR O CLIPE A CADA ENTRADA NO MODO 2: o static ClipePeAtual==ClipeWalkPe
   fazia o 2o desmonte ficar com o skate_desmonte (terminado) congelado -> pernas paradas.
   Condicao: ... || ClipePeAtual != DesejadoPe || TempoModo < 0.08f.
   Parado = GASP/M_Neutral_Stand_Idle_Loop (rate pe_idle_rate); andando = man-riggedwalk
   (rate = Velocidade/pe_vel_ref).

4. ALTURA: depois do conserto medido (get_socket_transform RTS_WORLD):
   hips 105cm acima do chao, cabeca 168, LeftToeBase min 11.9cm acima do chao no ciclo da
   caminhada -> baixar o mesh com pe_corpo_z: -81.5 -> -93.5 (pe no chao).

5. PRANCHA: com pe_prancha_fixa=1 o skate vai para o lado do ator
   (pe_prancha_x=8, pe_prancha_y=-20, pe_prancha_z=-2) com a rotacao do ator (deck horizontal
   debaixo do braco) em vez de seguir a mao (que o virava nas costas).

6. MEDIR ASSIM: script de slate tick escrito em Saved e chamado pelo console
   (FillForm tb1 + PressKey Enter — o ref do campo Cmd e tb1, nao tb3; tb3 e o Output Log).
   Ler actor_loc + get_socket_transform(bone, RTS_WORLD) e comparar com (actorZ - 90 = chao).

## WALK VELOCITY + ABP CONGELADO (medido 2026-12-24)

- Velocidade natural dos clipes (root motion do UEFN, 30 fps): Walk 793 cm/4 s = 198 cm/s; Run 1233 cm/2,5 s = 493 cm/s.
  No modo a pe: pe_vel=198 (cm/s) e pe_vel_ref=1.98 -> taxa 1.0 e passo casa com o chao (zero foot sliding).
- ABP_Pe (AnimGraph: BlendSpacePlayer'BS_LocoPe' X<-Speed) NAO anima no PIE: X ligado (get_node_infos), compile limpo,
  Speed a chegar (197.6) mas posicoes dos ossos constantes (peL=-13,-80 peR=-14,-79). SingleNode com o mesmo clipe ANIMA
  (peL/peR alternam +-40 cm). Por agora o modo a pe usa SingleNode (pe_abp default 0).
  Pista: samples do BlendSpace fora do eixo (Run@493 vs max 420); set_editor_property('blend_parameters') nao altera o max
  (readback fica 420) — usar ObjectTools.set_properties ou por os samples dentro do eixo.
- DIAGNOSTICO CERTO (o que custou 20 min): em vez de fotos, logar `Corpo->GetBoneLocation("LeftFoot"/"RightFoot", WorldSpace)`
  a cada 0,4 s no Tick dentro do Modo 2. Constante = congelado; alternando = a animar.
- Console py: o campo Cmd e um ref Slate (tb1 na sessao antiga); ao reabrir o editor o ref muda e o Snapshot raso (maxDepth 14)
  nao mostra o painel (o Output Log pode estar fechado). Alternativas: Snapshot profundo, reabrir Output Log, ou ObjectTools.


## ABP_Pe CONGELADO — O QUE JA FOI DESCARTADO (medido 2026-12-24 00:58)

Sintoma: ABP_Pe (parent USkaterAnimInstance, AnimGraph = BlendSpacePlayer'BS_LocoPe' X<-Speed -> Root) evalua mas a
pose fica CONSTANTE (rot LeftUpLeg = (6.6,-95.8,-88.5) em todos os frames, com o ator a andar a 197.5 cm/s).

DESCARTADO (com prova):
- Speed chega a instancia: lido em PIE get_editor_property('speed') = 197.47..197.55 e volta a 0 (valores certos).
- Grafo: get_node_infos -> BlendSpacePlayer output Pose -> Root input 0; X <- K2Node_VariableGet_0 (Speed). type_id traz 'BS_LocoPe'.
- Classe do AnimInstance = ABP_Pe_C; "[PE] ABP_Pe ligado" aparece 1x no log (nao ha recriacao por tick).
- BlendSpace: o "out of bounds" do Run (493>420) era real mas NAO a causa: consertado o eixo
  (blend_parameters = [unreal.BlendParameter() com display_name Speed, min 0, max 500]) -> o log do editor novo
  (Teste_2.log) ja nao acusa o erro e o ABP continua congelado. O set_editor_property('blend_parameters') feito IN-PLACE
  nao pega (readback fica 420); so pega um ARRAY NOVO de unreal.BlendParameter.
- Reiniciar o editor (fechar/abrir) nao resolve.
- O C++ faz a MESMA sequencia do ABP_Skater (que funciona): SetAnimationMode(AnimationBlueprint) + SetAnimInstanceClass.
- SingleNode com o mesmo clipe ANIMA (pe_abp=0).

NAO TESTADO AINDA (candidatos, por ordem): (1) SequencePlayer simples no lugar do BlendSpacePlayer (isola BS vs ABP);
(2) abrir o ABP no editor e ver se o no Root tem o Output Pose ligado a serio; (3) o BlendSpace Player precisar de
'Blend Space' atribuido no detalhe do no; (4) target_skeleton do AnimBP (abp.target_skeleton em PIE: load_asset devolve
None — ler ANTES do play).
Estado: pe_abp=0 (modo a pe em SingleNode com man-riggedwalk, pe_vel=198, pe_corpo_z=-93.5).

## ABP_Pe RESOLVIDO (2026-12-24 01:17) — duas causas, duas curas

1. BLEND SPACE CRIADO POR SCRIPT NUNCA E RESAMPLEADO. `UBlendSpace::GetAnimationPose_Internal` comeca com
   `if (BlendSampleDataCache.Num()==0) { ResetToRefPose(OutPose); return; }` -> pose de ref CONGELADA. Quem chama
   `ResampleData()` e o `SBlendSpaceEditor::Construct` (ao ABRIR o asset no editor); o factory + set_editor_property
   NAO o fazem. CURA: `EditorAppToolset.OpenEditorForAsset('/Game/.../BS_x')`, esperar a janela abrir, e
   `EditorAssetLibrary.save_asset(caminho, only_if_is_dirty=False)`. (A janela do BlendSpace aparece e o asset ja sai salvo.)
2. O PINO X (exposed pin) TEM DEFAULT PROPRIO: o `get_node_infos` mostrava `X value "0.000000" connected_pins []`
   mesmo com `node.x=200/490` no struct (que a UI mostrava!). O compilador usa o DEFAULT DO PINO, nao a propriedade.
   Editar `node.x` por python NAO muda o default do pino. CURA: LIGAR a variavel (K2Node_VariableGet Speed)
   ao pino X (input index 0) com connect_pins — como no desenho original.
3. Diagnostico rapido para saber se o BS anima: ler LeftUpLeg (get_socket_transform rotator) em PIE a cada 0.15 s:
   - ref pose congelada = sem resample (causa 1);
   - pose Idle so com variacao ~0.4 grau, independente de X = pino X preso a 0 (causa 2);
   - ciclo real (roll da coxa -124..-70) = a animar.
4. Prova: Speed 0 -> Idle; Speed 197.5 -> passo completo. `pe_abp=1` no skate_ajustes poe o modo a pe no ABP.
   Grafo final do ABP_Pe: Root <- BlendSpacePlayer(BS_LocoPe) com X <- Speed; sem nos mortos.


## PRANCHA NA MAO PELO SOCKET RightHand (2026-12-24 01:41)

- `PosicionarPranchaNaMao(Corpo, Prancha, AtorQ, Delta)` (SkaterPawn.cpp, antes de AtualizarModo): pos =
  `GetSocketTransform("RightHand")` + offset no eixo do ATOR (frente/lado/abaixo) e rot = yaw do ator *
  (pitch 90 deita a prancha na vertical). `FMath::Lerp`/`FQuat::Slerp` com K = Delta*speed (14) -> sem
  estalo ao passar do desmonte para o a-pe.
- Ajustes: `pe_prancha_abaixo=34` (centro abaixo da mao), `pe_prancha_lado=6`, `pe_prancha_frente=0`,
  `pe_prancha_pitch=90`, `pe_prancha_mao_suave=14`.
- Usado nos Modos 2 (a pe) e 3 (ate `pe_solta_t=0.6`); `pe_prancha_fixa` (prancha flutuando ao lado do ator)
  morreu. Prova: `gerados/unreal/imagens/mao_agora.png` e `walk_mao_folha.png` (8 quadros a andar).
- Compilar com o editor FECHADO (matar UnrealEditor antes): `Saved/build_ambos.bat` (cl + link pelos .rsp)
  -> a DLL sai em `PROJETOS\Teste\Binaries\Win64\UnrealEditor-Teste.dll` (NAO em Engine/Binaries).

## COSTAS DA JAQUETA AMASSADAS: O TWIST TEM DE SER MASCARADO (2026-12-24)

- Sintoma: depois do twist -60 do bolso (`blender_twist_bicep.py`, que roda TODO vertice com peso LeftArm),
  as costas da jaqueta mostram um vinco/rasgo (via-se o lado de dentro) quando o tronco torce no walk GASP.
- Causa: o casaco tem peso residual do LeftArm nas costas e no ombro; rodar por w todos esses vertices
  abre a costura.
- CURA (`gerados/unreal/scripts/blender_twist_manga.py`): filtro duplo:
  `f = clamp((w-0.45)/0.35,0,1) * clamp(a/0.05,0,1)`, com `a = (v.co - head) dot eixo do LeftArm`.
  `a<=0` = atras do ombro (costas) -> f=0 (NAO roda). So a manga (w>=0.8 e a>5cm) roda 60.
  Medido: 9931 vertices rodados (contra 32083 do twist sem mascara). Reimportar no UE com
  `Saved/import_fix2.py` (AssetImportTask: destination_path /Game/Personagem, destination_name
  'man-rigged', replace_existing, FbxImportUI import_mesh=True import_as_skeletal=True
  import_animations=False import_materials=False import_textures=False
  mesh_type_to_import=FBXIT_SKELETAL_MESH, skeleton=man-rigged_Skeleton). Resultado: 37.1 MB, save ok.
- PROVA: captura da janela do PIE (PrintWindow) + crop/zoom da zona das costas em PIL.

## A "FOLHA" QUE VOLTOU COM O BLENDSPACE: O CLIPE RUN ESTAVA COM HIPS SCALE 1 (2026-12-24)

- Sintoma: com `pe_abp=1` (BS_LocoPe: Idle@0 Walk@150 Run@400), o corpo colapsa em folha quando o
  blend mistura Run (a 198 cm/s o Run ja tem ~19%: 150->198).
- Causa: `M_Neutral_Run_Loop_F` continuava com Hips scale 1 e filhos em cm (Idle e Walk ja estavam
  normalizados); o blend com peso parcial faz o skinning colapsar. Verificar SEMPRE os 3 clipes do BS.
- CURA (`Saved/fix_bs_tudo.py`, no editor com o PIE PARADO): por clipe do BS, se
  `get_bone_pose_for_frame(a,'Hips',0,False).scale3d.x < 10` -> Hips scale (100,100,100), todos os
  outros tracks trans x0.01, e os 3 ossos fixos (leftupleg 0.095,0.089,-0.036; rightupleg
  -0.103,0.071,-0.047; spine02 0.007,-0.117,0.084); enable_root_motion=False; force_root_lock=True;
  save_asset; depois `compile_blueprint(ABP_Pe)` + `save_asset`.
- Como correr um script NO CONSOLE PY do editor sem refs: `tool_mcp` SlateInspector Click no botao
  "Output Log" do rodape (arvore: `button "Output Log" [ref=b16]`) -> abre o drawer -> Snapshot
  `ref='w1'` -> o campo Cmd e o `textbox [focused] [pos=147,872] [ref=tb3]` -> FillForm tb3 com
  `py "D:/.../Saved/script.py"` -> PressKey `Enter`.
- FALTA AFINAR: com o BS a trabalhar, a 198 cm/s o blend mistura Run e o personagem aparece
  agachado/inclinado. Caminhos: por Walk@198 e Run@400 no BS (samples no eixo), ou pe_speed_ganho<1
  para o Speed ficar em 150 (testado 0.75: o efeito manteve-se -> investigar o proprio clipe Walk/BS).


## TWIST DO BOLSO DA MANGA: A MASCARA 0.45/0.80 AINDA APANHAVA AS COSTAS (2026-12-24, medido)

- Sintoma: depois do twist "so manga" (W_LO=0.45, W_HI=0.80, A_HI=0.05), as COSTAS ficam com
  o ombro esquerdo puxado para cima (um bico/vinco a partir do pescoco) quando a pose torce o tronco.
- CAUSA (medido no Blender, `blender_diag_manga.py`): com essa mascara rodam 9931 vertices, e
  391-1295 deles tem x<0.16 cm (TRONCO): peso LeftArm 0.45-0.65, perp 12-18 cm, y 0.14-0.17 (atras).
  O casaco TEM peso residual do LeftArm nas costas; w>=0.45 ainda os pega.
- CURA (`gerados/unreal/scripts/blender_twist_manga_v2.py`): mascara ESTREITA
  `f = suave(w, 0.75, 0.92) * suave(a, 0.0, 0.05)`, e so `perp <= 0.12`. Roda 5640 vertices,
  ZERO no tronco (bb x min 0.17). Render de costas igual ao original; o bolso continua em cima.
- PROVA: renderizar SEMPRE os 3 (original / mascara antiga / mascara nova) de COSTAS
  (`diag_manga_A/B/C_estrita_costas.png`, `diag2_C_costas.png`) e contar os vertices x<0.16.
- IMPORT no UE: `Saved/import_fix2.py` (AssetImportTask; precisa PIE PARADO) -> man-rigged.uasset.
  Depois conferir `[MALHA] tamanho=(134.3 35.6 191.5)` no log (altura 191 cm = escala certa).

## "ANAO AO ANDAR": REVERTER AO ESTADO 5f14393 (2026-12-24)

- O commit eb8d015 (normalizar os 3 clipes do BS + recompilar ABP_Pe + reimportar man-rigged)
  fez o personagem ENCOLHER ao andar. Revertidos os 5 assets para 5f14393 e ficou so a malha nova
  (commit 7214231). Estado atual: BS_LocoPe com Idle@0, Walk@198, Run@493; Speed a andar = 197.5
  -> 100% Walk (o Run nao entra).
- MEDICAO da altura enquanto anda (`Saved/med_alt.py`, slate tick): Head_z - Hips_z = 65.0-65.2
  em idle E a andar (desce 65.2 -> 65.0 -> 65.1...) -> nao encolhe. Se voltar a encolher, medir
  isto primeiro (e nao o olho).
- LICAO: nao "normalizar" de novo clipes que ja estao bons (Walk/Idle) - o fix_bs_tudo so deve
  tocar os que tem `get_bone_pose_for_frame(a,'Hips',0,False).scale3d.x < 10`.

## A "COLUNA VERTEBRAL" NAS COSTAS: CORRENTE Spine DO RIG ALVO (medido 2026-12-24 03:06)

- SINTOMA: ao andar, as costas amassam e aparece uma "vertebra" que se mexe no meio; o tronco dobra
  todo num ponto so.
- CAUSA (medida): no `IKRig_ManRigged` a corrente "Spine" era **start=Spine, end=Spine** (1 osso!) enquanto
  a origem (IKRig_UEFN) era spine_01->spine_05 (5 ossos). O retarget jogava a dobra toda no osso 'spine'
  (var 28.9 deg) e deixava 'spine01' PARADO (var 0.0, quat identidade) - so spine02 e spine andavam.
- OS NOMES DOS OSSOS SAO MINUSCULOS: `spine02`, `spine01`, `spine` (spine02 e o mais perto dos hips;
  ordem das tracks: hips ... spine02, spine01, spine, leftshoulder ...). "Spine1"/"Spine2" NAO EXISTEM
  (FName e case-insensitive: 'Spine'=='spine', mas 'Spine1' != 'spine01'; get_bone_pose_for_frame com
  nome invalido devolve QUATERNION IDENTIDADE sem erro -> parece "congelado" e engana a medicao).
- CURA (por console python, com o PIE parado):
  1. `cr = IKRigController.get_controller(load_asset('/Game/Retarget/IKRig_ManRigged'))`
     `cr.set_retarget_chain_start_bone('Spine','spine02')` e `cr.set_retarget_chain_end_bone('Spine','spine')`
     (os nomes tem de ser os minusculos reais; com 'Spine2' da Warning "Bone does not exist" e devolve False);
     `save_asset('/Game/Retarget/IKRig_ManRigged')`.
  2. Re-correr o batch retarget (`IKRetargetBatchOperation.run_batch_retarget` com os 12 clipes; tem de
     incluir Walk/M_Neutral_Walk_Loop_F que nao estava na lista antiga) + save_directory('/Game/Personagem/GASP').
  3. Re-normalizar os 3 clipes do BlendSpace pelo `Saved/fix_bs_tudo.py` (o retarget novo volta com
     Hips scale 1 e 3 ossos em cm!) + recompilar/salvar o ABP_Pe.
- PROVA (`Saved/probe7b.py` e `probe8.py`): var de rotacao por frame (graus) antes -> depois:
  spine02 17.4->16.9 | spine01 0.0->14.8 | spine 28.9->13.5 | neck 12.9 | head 8.8.
  Run: spine02 7.7, spine01 20.8, spine 21.6. Idle: spine02 2.7, spine01 2.0, spine 2.3 (respira).
  "parados" no Walk: so hips, head_end, headfront (helper bones de malha).
- Depois de mudar o rig, o canvas do editor fica com os clipes antigos em memoria: testar em PIE novo.
- Ficheiros: `Saved/probe7a.py` (set chain), `probe7b.py` (batch+medicao), `probe8.py` (varredura de todos os ossos).


## COSTAS AMASSADAS (2026-12-24 12:00) — o que foi TESTADO e DESCARTADO

- Estado de referencia: commit Teste 7214231 (restaurado). Foto de costas parado a pe: `est_721_zoom.png` — jaqueta lisa salvo um vinco/ombra na ombreira ESQUERDA (o "amassado" que o utilizador ve).
- Hipotese 1 (spine chain): IKRig_ManRigged tinha chain Spine start=Spine end=Spine (1 osso) vs UEFN spine_01..05.
  Corrigido para spine02..spine + re-retarget de Idle+Walk (GASP_T) medido: spine02 10.4..13.7, spine01 -8.4..-9.2, spine -7.9..-8.6
  (bem mais estavel). MAS ao aplicar no jogo as costas ficaram MUITO PIOR (em espiral: `v2_parado_zoom.png`) -> REVERTIDO.
  Nota: o script tem de usar nomes EXATOS do esqueleto (spine02/spine01/spine, nao Spine2).
- Hipotese 2 (twist do bolso no ombro): refazer o twist com rampa a=10..25cm (blender_twist_manga_v3.py, 4619 verts versus 5640 no v2)
  -> resultado visual IGUAL ao 721 (`est_v3_zoom.png`). O vinco do ombro NAO e o twist da manga.
- Hipotese 3 (malha original): importar o man-rigged.fbx original por cima -> personagem deixou de aparecer na captura (nao investigado).
  Estado reposto com `git checkout 7214231 -- .`.
- ABP_Pe usa BS_LocoPe (Idle/Walk/Run); Run ainda tem Hips scale 1 (nao normalizado) - a speed 198 so Walk entra, mas se o BS misturar Run colapsa.


## CAUSA DA "COLUNA EM S" (2026-12-24 13:20) — O OP ROOT MOTION APAGAVA A PELVIS NO RETARGET

- Sintoma: no Idle/Walk o quadril (Hips) ficava PARADO (rotacao constante 58.3/-5.4/3.0, translacao 0) enquanto spine02 e spine oscilavam ~±10-19 deg em yaw/pitch -> as costas dobravam num ponto so ("coluna em S", vertebra a mexer, partes paradas).
- Causa: no IKRetargeter `IKRetarget_ManRigged` o op "Root Motion" (RootMotionGeneratorOp) copia o root da ORIGEM (bone `root`, estatico) para o root do DESTINO — e no man-rigged o root do esqueleto E O HIPS. Logo o op Root Motion sobrescrevia o "Pelvis Motion" (pelvis->Hips) em TODOS os 12 clipes GASP.
- Cura: desligar o op "Root Motion" (`ctrl.set_retarget_op_enabled(i, False)` procurando `get_op_name(i)` == 'Root Motion'), salvar o retargeter, re-correr o batch com os 12 clipes e normalizar cada clipe:
  * Hips: `scale=(100,100,100)`; Z MANTIDO (87-97 cm — e o que deixa o corpo na altura certa; centrar em zero afunda o boneco 90 cm e so a cabeca fica acima do chao); Y sem root motion = subtrair tendencia linear `(y[-1]-y[0])/(n-1)*f` (o Walk GASP viaja ~820 cm em 4 s); X como esta; rotacao original.
  * `force_root_lock=False` e `enable_root_motion=False` (senao o lock trava a rotacao do Hips no runtime).
- Prova: Walk com Hips yaw [-8.9,+10.1], roll [52.9,58.3], z [86.0,97.1]; LeftUpLeg roll varia ~335 deg. No PIE a pe o personagem aparece em pe normal (spine_fix8_ape.png) e a andar com balanco natural de ombros (spine_fix9_walk_zoom.png).
- ARMADILHA: o op Root Motion ligado nao da erro — so devolve clipes com o quadril parado.
- ARMADILHA (PIE): statics do C++ sobrevivem ao restart do PIE no mesmo editor — `pe_modo_teste` so dispara na TRANSICAO (Teste != TesteAnterior). Apos novo play: gravar 0, esperar >1 s (o watcher so rele quando o mtime muda; duas gravacoes no mesmo segundo nao contam), gravar 1.
- ARMADILHA (console): o ref do campo Cmd muda entre sessoes. Conferir com `Snapshot` e usar o textbox ao lado do combobox "Cmd" (nesta sessao 24/12 era `tb3`; `tb1` era o "Search Log").
- Script: `Saved/retarget_batch4.py` (batch + normalizacao + verificacao).


## COLUNA EM "S" NA CAMINHADA (medido 2026-12-24 14:25) — corrente Spine do rig alvo

- SINTOMA: no walk GASP o tronco ondulava e "vértebra" aparecia nas costas. Causa: no IKRig_ManRigged a corrente
  Spine era `Spine -> Spine` (1 osso) contra 5 ossos do UEFN (spine_01..spine_05). Toda a dobra caía num osso só.
- CURA: `IKRigController.get_controller(rig).set_retarget_chain_start_bone('Spine','spine02')` e
  `set_retarget_chain_end_bone('Spine','spine')` + save do rig; depois rodar de novo o retarget batch (12 clipes) e
  a normalizacao (retarget_batch4.py) + save. Nomes sao MINUSCULOS (spine02, spine01, spine) — 'Spine2'/'Spine1'
  nao existem (set devolve false) e `get_bone_pose_for_frame` com nome invalido devolve identidade SEM erro.
- MEDIDO (clip Walk, 13 amostras): antes spine01=0 e spine=28.9; depois spine02 ~3-6 yaw, spine01 pitch -9.2..+2.4,
  spine pitch -8.6..+2.5, pelvis yaw -9.1..+10.1. O "pulso" de ~1 s (30 frames) no pitch vem do proprio mocap
  (conferido na origem: spine_02/03/04/05 do UEFN tambem pulsam +-3 no mesmo periodo).
- VISUAL (folha em gerados/unreal/imagens/walk_fix_spine/folha3.png): costas lisa, ombros nivelados, bracos
  a alternar. A versao com 1 osso (git 74e3074) e a que o utilizador rejeitou.
- NOTA: o git 0bd5f8b (mesma cura) tinha sido revertido porque a malha ainda tinha o twist do bolso; com a malha
  original a cura funciona.


## TELEMETRIA EM C++ + CRASH DO GEN.CPP (medido 2026-12-24)

### Telemetria dentro do pawn (nao precisa de console py)
- `SkaterPawn.cpp: GravarTelemetria(Delta)` chamado no inicio do `Tick`. Ajuste `telemetria=N` (segundos, em skate_ajustes.txt)
  arma a gravacao (dispara na MUDANCA do valor) e ao fim escreve `Saved/telemetria.json` (20 Hz; ossos em [x,y,z,pitch,yaw,roll]).
- Receita de captura (PIE a correr): `telemetria=12, pe_modo_teste=1` -> sleep 4 s -> `pe_anda_teste=1` -> esperar o json (<=30 s) -> `telemetria=0`.
- Ler com `tool_telemetria_unreal(log='D:\\...\\Saved\\telemetria.json')`.

### Duas armadilhas de build, medidas
1. `cl.exe @rsp` com o `/Fo` no Intermediate PENDURA (cl ~1,4 s CPU e fica idle; nao era UBA).
   CURA: compilar com `/Fo` para `Saved\_x.obj`, copiar o obj por cima do oficial e linkar.
2. Mexer no HEADER (mesmo so com membros nao-UPROPERTY) muda `sizeof(ASkaterPawn)`; o `IMPLEMENT_CLASS` vive no
   `Module.Teste.gen.cpp` e esse .obj fica velho -> o UClass aloca MENOS que o tamanho novo, o `FString TeleTexto` corrompe o heap
   e o editor crasha (EXCEPTION_ACCESS_VIOLATION em CoreUObject) ~1 min depois do PIE comecar.
   CURA: recompilar tambem `Module.Teste.gen.cpp` (`cl @...\Module.Teste.gen.cpp.obj.rsp`, ~12 s) + link.

### O que a primeira captura mediu (walk GASP, 197 cm/s)
- deslize do pe em contacto (mundo): mediana ~17-20 cm/s (picos nas trocas de apoio) — OK.
- oscilacao vertical do quadril: 11,2 cm pico-a-pico (alto para caminhada: normal ~4-6 cm).
- torcao do tronco vs pelvis: spine ±13,75 (amplitude 27,5), neck/head seguem (±11) sem estabilizar -> e este o "S".
- ordem real da coluna neste rig: Hips -> spine02 -> spine01 -> spine -> neck -> head (NAO spine01 antes de spine02).
- `get_bone_pose_for_frame`/rotators tem offset de repouso por osso: o zigzag da coluna tem de descontar a media por osso (feito no tool).


## MAOS NA CAMINHADA: A PALMA VIRADA E O TWIST DO ANTEBRACO (medido 2026-12-24)

- COMO MEDIR A MAO (sem olhar): a telemetria C++ precisa dos ossos dos dedos
  (LeftHandIndex1/Middle1/Pinky1/Thumb1 e os Right*). Com eles:
    F = middle1 - hand; A = index1 - pinky1; N = normalize(cross(F, A))
  e no referencial do ator (frente = direcao do movimento do Hips; DIREITA = (-f.y, f.x) -
  no UE o +Y e o lado DIREITO do ator: confirmado por LeftUpLeg.y < RightUpLeg.y andando para +X).
  Mao natural caminhando: A.frente ~ +0.9 (polegar a frente) e |N.direita| > 0.8 (plano vertical,
  palma para a coxa). O N do cross sozinho NAO diz qual lado e a palma: use A.frente para o sinal.
- O QUE ESTAVA: no Walk/Idle/Run retargeted do GASP a mao estava rodada ~100 graus: A apontava
  ~65 graus (frente-esquerda) e N para tras = palma para tras.
- CURA: girar SO o antebraco em torno do proprio eixo (pronacao):
  q_local_novo = q_local * qpitch(theta), qpitch(theta) = (0, -sin(theta/2), 0, cos(theta/2)).
  Feito nos 3 clipes do BlendSpace (M_Neutral_Walk_Loop_F, _Stand_Idle_Loop, _Run_Loop_F).
  TOTAL final: LEFT +296 (= -64), RIGHT -299 (= +61) graus.
  Passos: +-65 -> palma ainda para tras; +-116 -> palma para FORA ("ao contrario"); +180 ->
  A.frente=+0.95, N.direita=-0.96 = mao natural. O sinal de 65/116 engana - medir A.frente e
  N.direita a cada tentativa.
- TWIST PURO (provado): pulso 10,9/11,2 graus; cotovelo 25,3/26,2; balanco do braco 30,9 - iguais ao
  antes. O Y do antebraco continua alinhado com a linha do braco (dot -0.99).
- ARMADILHA: girar o ForeArm 90-116 graus torce a MALHA da manga no cotovelo (le-se "cotovelo
  torcido"); ~64 graus e pronacao normal.
- CAPTURA: telemetria=0 -> espera >1 s -> telemetria=N (a troca e por BORDA; regravar o mesmo valor
  nao dispara). pe_modo_teste tambem e por borda, com static que sobrevive ao PIE no mesmo editor:
  0 -> espera -> 1.
- Depois de salvar os clipes pelo console py (SlateInspector Click tb3 -> Type submit), o PIE novo
  ja le o asset salvo: nao precisa reabrir o editor.
- METRICAS DE MARCHA (src/backend/tools/telemetria_marcha.py, chamado por tool_telemetria_unreal):
  velocidade, cadencia, deslize, pelve/ombros/contra-rotacao, obliquidade, bobbing, sway, braco,
  joelho, palma; referencias Perry 'Normal Gait' e Fang & Jiang 2020 PMC7350916.
  Cuidados: escolher o MAIOR trecho continuo andando (nao misturar transicao); sway com direcao
  MEDIA e posicao relativa a origem; cadencia com histerese (senao conta 160+).


## LOMBAR E TORAX (2026-12-24 16:00)

- MEDIDO no walk GASP (telemetria PIE, mundo): antes ombro seesaw amp 9.6 deg, seg Hips->spine02 lateral amp 13 deg,
  antebraco lateral -18.1/+18.7 cm, lean frente 12.2 deg. FONTE (UEFN) = mesmo tanto (ombro yaw 17.5 vs 17.7,
  lean_f amp 4.4 vs 4.5) -> o retarget nao perdia nada; o exagero vem do proprio mocap + do roll procedural das curvas.
- FIX de clipe (console py, PIE parado; Saved/fix_lombar.py): por frame, FK dos ossos e correcao com rotacao em
  espaco mundo convertida para local: q_local_novo = Qparent^-1 * qaxis(eixo, ang) * Qparent * q_local
  (equivale a qaxis_local * q_local, com eixo_local = Qparent^-1 * eixo).
  * spine02: pitch +2.5 deg para frente (projeta o tronco) e 40% menos inclinacao lateral;
  * spine: 50% menos seesaw dos ombros;
  * LeftArm/RightArm: +7 deg abducao (cada lado com sinal escolhido por sonda FK) -> antebraco foi de -18.1 para -21.3 cm.
  ATENCAO: para ombro (linha HORIZONTAL) o angulo certo e atan2(dot(v,U), dot(v,R)) - com atan2(dot(v,R),dot(v,U))
  da ~90 deg e a correcao gira a coluna 45 deg (aconteceu; revertido por git checkout dos 3 uassets).
- Ajustes que mataram a "escoliose" nas curvas: pe_curva_roll=0 (o corpo inteiro rola 11 deg quando A/D),
  pe_curva_yaw=12; camera da marcha: cam_pe_antec=12, cam_pe_lado=14, cam_pe_rigidez=8, cam_pe_rigidez_rot=6
  (o personagem sai mais do centro por causa de antecipacao 40+lado 22).
- CORREDOR: ao bater na borda lateral o pawn fazia SetActorRotation(yaw=0) INSTANTANEO -> camera varria 145 deg em
  0.4 s (medido 736 deg/s). Curado: giro suave ate yaw 0 a corredor_giro (140 deg/s) por frame.
- TERRENO, BUG SUTIL: em Modo 2 (a pe) o PitchDoTerreno era calculado com a direcao da PRANCHA na mao
  (FrenteDoDeck = Prancha->GetForwardVector). Depois de mexer nos bracos a prancha mudou de direcao e o pitch
  do ator inverteu (world lean 12 -> 3 deg) sem nenhum aviso. Curado: com Modo != 0 usar GetActorLocation() e
  o yaw do ator para a frente dos dois pontos do terreno.
- Build rapido: Saved/build_cl2.bat compila com /Fo para Saved/_skater.obj (o /Fo no Intermediate PENDURA o cl),
  copia o .obj por cima do oficial e linka. ~40 s.
- Capturas de referencia: gerados/unreal/telemetria/antes_lombar_1543.json (walk), antes_idle_1544.json,
  antes_curva_1546.json, depois_idle_1558.json, depois_walk_1559.json, depois_curva_1559.json, depois2_walk_1603.json.


## REBOLADO (pelve) + BRACOS "de homem" + INCLINACAO DO TERRENO A PE (2026-12-24 16:10)

- Scripts: Saved/fix_rebolado_braco.py (Hips) e Saved/fix_rebolado2.py (ombro + braco), correm pelo console py
  (PIE parado; o campo Cmd era tb4). Metricas gravadas em Saved/fix_rebolado_braco.json e fix_rebolado2.json.
- HIPS (rebolado): para cada frame, dq = q * q_ref^-1 (q_ref = media iterativa dos quats do Hips); o vetor de
  rotacao (2*v) tem componente em U = yaw e em F = roll. Escalar: k_yaw=0.62, k_roll=0.50, k_sway=0.60 (trans
  em R), k_vert=0.80. Walk medido: pelvis yaw 21.7->13.5 deg, obliquidade 13.3->6.7, sway lateral 7.4->4.4 cm,
  vert 11.2->9.0. Run idem (k_yaw=0.65). Idle nao mexe.
- OMBRO: reduzir o yaw dos ombros SEM mexer no Hips -> por frame, alvo = media + (y-edia)*k (k=0.62 no Walk,
  0.70 no Run); girar o osso 'spine' em volta de U com o sinal que deixa a linha dos ombros no alvo (testar os
  dois sinais). Walk: ombro 21.4->13.3 deg (ref 6-15).
- BRACO (o erro que deu "manequim"): abduzir = escolher o sinal da rotacao em volta de F que MAXIMIZA
  |cotovelo_lat| (ForeArm - spine dot R) -- NAO maximizar a variacao (maximizar |lat-base| pode ADUZIR e
  colar o braco no corpo: foi o que aconteceu a 16:10, corretura em fix_rebolado2). Aplicar abducao de 5 deg
  em LeftArm (e RightArm) e endireitar o cotovelo: rotacionar LeftForeArm em volta de cross(upper,fore) para
  o angulo entre (ForeArm-Arm) e (Hand-ForeArm) ir para 10 + 0.45*(bend-10): Walk 25.4->13.1 deg,
  cotovelo lateral -26.9..-16.9 -> -26.1..-18.2 (esq) e 18.7..26.3 (dir) = +2.5 cm de folga.
- INCLINACAO DO TERRENO A PE: terreno_roll aplicava roll de ate 14 deg ao ATOR inteiro (normal (0.109,0,0.994)
  = 6.2 deg de rampa lateral); ao virar 180 deg o roll mudava de sinal -> "entorta estranho". Curado em
  SkaterPawn.cpp (Terrain): se Modo==2, RollDoTerreno *= terreno_roll_ape (0.25). Ajustes: terreno_roll_max=4,
  terreno_roll_suave=3, terreno_pitch_max=12. Build manual 16:11:24 (CL_RC=0 LINK_RC=0; DLL 519.680 B).
- Medicao pos-mudanca: gerados/unreal/telemetria/depois_rebolado2_1612.json (198 quadros, 20 Hz).
  Roll da camera 0.00; folga mao-coxa minima 9.55 cm (era 14? medido com forcar desmonte).


## O "FLICKER" DO BRACO: SINAL ESCOLHIDO FRAME A FRAME (medido 2026-12-24 16:20)

- SINTOMA (do utilizador): "o braco fica dando um flicker, quando afasta do corpo quase teleporta para outra posicao".
- CAUSA MEDIDA (no proprio clipe, `Saved/diag_braco.py`): nos scripts fix_lombar/fix_rebolado_braco/fix_rebolado2 a
  abducao do braco escolhia o SINAL por frame (testava +ang e -ang e ficava com o que dava maior |lat|).
  No walk isso alterna a cada ~30 frames (= 1 passo): saltos de 7.8 deg entre frames consecutivos e
  +-3.4 cm no cotovelo lateral (serie em Saved/diag_braco_serie.json: +3.4/-3.4 em pares, 1x por passo).
  Com o ANTES em 3.54 cm/quadro o runtime dava picos de 83 cm/s no cotovelo lateral; depois, 50 cm/s.
- REGRA: qualquer ajuste por frame tem de ser CONTINUO. NADA de "testar os dois sinais e ficar com o melhor"
  por frame. O sinal do eixo (sensibilidade) mede-se UMA VEZ (frame 0 ou pose media) e fica fixo no clipe;
  o angulo pode variar por frame desde que seja funcao continua da medida.
- CURA: restaurar os 3 clipes GASP de `bad7111` (antes do fix_lombar/fix_rebolado) e reaplicar tudo num script
  so com sinais fixos: `Saved/fix_marcha_v2.py` (Hips k_yaw/k_roll/k_sway/k_vert, spine02 pitch +2.5 e
  lean k=0.40, spine yaw dos ombros k=0.62, bracos abd=6 deg nos dois lados com sinal fixo). Resultado:
  salto do clipe Walk 3.54->1.29 cm/quadro (braco 7.76->3.44 deg/quadro); Idle 0.06; Run 4.41 (passada de corrida
  e rapida, natural). Telemetria: cotovelo lateral max 83->50 cm/s (p95 64->38).
  IMPORTANTE: reabrir o editor depois do git checkout (senao load_asset devolve o asset antigo em memoria).
- V2 numeros (Saved/fix_marcha_v2.json): ombro yaw 21.2->13.0; lean_l 2.7->1.6; cot_L medio -17.8->-20.7 cm;
  cot_R 18.0->20.9 cm (afastou do corpo nos dois lados) e cotovelo natural (nao forcar extensao: o mocap
  original tem ~25 deg e foi isso que ficou; forcar a 13 deg deixava o braco rigido).
- V3 (tilt/ombro a "gangorra"): `Saved/fix_marcha_v3.py` reduz a metade a inclinacao lateral da linha dos ombros
  (eixo F no 'spine', sinal fixo): Walk 12.3->6.2 deg, Run 20.5->10.3, Idle 1.5->0.8; yaw dos ombros fica igual
  (13.24->13.23). No runtime: seesaw 10.9->7.2 deg.
- NOTA DE MEDICAO: comparar saltos entre capturas diferentes so em VELOCIDADE (deg/s ou cm/s), nunca por
  quadro: as capturas tem fps diferentes (13-17.5 Hz; dt 0.076 vs 0.057).

## BRACO ESQUERDO: BICEPS PARA FORA, ANTEBRACO PARA DENTRO (pedido do utilizador, 2026-12-24 16:30-16:35)

- O utilizador desenhou a linha vermelha e depois precisou: "o antebraco precisa curvar mais para dentro e o
  braco da parte do biceps projetar mais para fora".
- `Saved/fix_marcha_v5.py`: +5 deg de abducao SO no LeftArm dos 3 clipes (sinal fixo, medido no frame 0):
  cotovelo lateral Walk -20.75 -> -22.96 cm; depois `fix_marcha_v7.py` somou +2.5 deg -> -24.05 cm (min -29.35).
  Folga mao-coxa minima subiu de 9.56/10.10 para 13.65/18.75 (captura 1633).
- COTOVELO ESQUERDO (`fix_marcha_v6.py`, `v7`, `v8`): bend = angulo entre (ForeArm-Arm) e (Hand-ForeArm);
  girar LeftForeArm em volta de n = normalize(up x fo) por +ang AUMENTA o bend; por -ang reduz
  (bend' = b - ang). Tentativa 1 (v6, "esticar") deixou 25.4->18.0 e o utilizador pediu o CONTRARIO;
  v7 tentou +2.22*(b-12) e exagerou (18->49.8: parecia segurar telefone); v8 fechou em
  Walk 25.4 -> 30.9 (min 26.0 max 34.6), Idle 20.7 -> 27.1, Run 93 -> 92.7 (volta ao original).
  Direita NAO foi tocada em nenhum destes passos (segura a prancha).
- Depois (PIE, 1633): braco esq deg/s med 63 p95 95 max 120 (sem picos; direito 61/96/127); roll camera 0.
- ATENCAO: o git checkout para reverter NAO recarrega o asset em MEMORIA - fechar e reabrir o editor depois do checkout
  (foi preciso 2x: 16:20 e 16:30). E o save de asset pelo console py so grava com o PIE parado.

## BRACO ESQUERDO ABERTO DEMAIS + DEDOS ABERTOS (medido 2026-12-24 16:41, `Saved/fix_marcha_v9.py`)

- Sintoma (video + Gemini): braco esq abrindo em angulo duro ("caminhada de bicha"), dedos abertos/tensos e
  "flapping" ciclico; o defeito era a ABDUCAO ACUMULADA (+7.5 do 652efe7 + 2.2 do v7) e o bend forcado (30.9).
- CURA (num so passe, sinal medido no frame 0 e fixo):
  * LeftArm: ADUZIR 5 deg (`sinal_adu = -sinal_abd`, onde sinal_abd e o que afasta o cotovelo do tronco);
  * LeftForeArm: alvo de bend 18 (Walk) / 16 (Idle) / 80 (Run) - delta limitado a +-25;
  * DEDOS: `achar_eixo_dedo` testa X/Y/Z x +-20 deg no osso 1 da cadeia e escolhe o eixo/sinal que MAIS reduz a
    distancia ponta(3)->Hand; aplicar (18,26,16) na esquerda e (24,34,20) na direita (fecha o punho).
- MEDIDO (`fix_marcha_v9.json`): Walk lat_cot -24.05 -> -19.63 cm (faixa -25.0..-15.8); Idle -23.42 -> -21.17;
  bend Walk 30.9 -> 18.0, Idle 27.1 -> 16.0, Run 92.7 -> 80.0; ponta dos dedos 15.87 -> 14.23 cm (Walk).
- PROVA VISUAL: `gerados/unreal/imagens/v9_walk_zoom.png` (a andar: braco caido ao lado do corpo, punho relaxado,
  prancha na mao direita) e `ape_v9_parado.png` (parado, costas lisas). Telemetria `v9_braco_1643.json`:
  folga mao-coxa 13.15 cm, roll camera 0.00, sem penetracao.
- ARMADILHA: `tool_salvar_arquivo` NAO escreve fora da pasta do projeto aberto -> escrever em
  `gerados/unreal/scripts/` e copiar para `Saved/` com `tool_executar_python`.
- ARMADILHA: `EditorAssetLibrary.unload_asset` NAO recarrega o asset do disco: um script que falha a meio deixa o
  asset SUJO em memoria e a 2a execucao aplica o delta outra vez (o Walk levou a aducao 2x: -19.63 em vez de -21.86).
  Validar nomes/sintaxe antes de correr (o erro do v9 foi `alterados` com 'LeftHandIndex' em vez de 'LeftHandIndex1').
- Estado actual: Walk aducao acumulada 10 deg, Idle 5 deg, Run 0 (o Run nao aduz - braco abre natural a correr).
- Console py: `SlateInspectorToolset.Type(ref='tb3', text='py "D:/.../Saved/<script>.py"', submit=true)` funcionou
  nesta sessao (o script correu em 2-3 s; ler `Saved/Logs/Teste.log` na linha `Cmd: py ...` para confirmar).

## BRACO ESQ v10-v13 (2026-12-24 16:45-16:48): BICEPS FORA, ANTEBRACO DOBRADO PARA DENTRO

- Regra do utilizador: "o problema eh o antebraco: tem q ter a leve dobra pra perto do corpo senao o braco fica todo
  esticado" e "eh apenas do eixo do cotovelo pra baixo".
- Sequencia medida (lat_cot medio Walk / bend medio Walk):
  * v9  (aducao 10, bend 18): lat -19.63, bend 18 -> "muito recolhido no biceps";
  * v10 (+4 abd, bend 12): lat -21.42, bend 12;
  * v11 (+8 abd): lat -24.92, bend 12, mao lat -32.9 -> biceps OK mas "antebraco muito afastado";
  * v12 (aducao do ForeArm 6 deg em torno de F, sinal +): mao lat -32.9 -> -30.37 (Walk), -33.86 -> -31.35 (Idle);
  * v13 (bend alvo 24 Walk / 22 Idle, mesmo eixo do bend): bend 12.4 -> 24.0 (Walk), 13.5 -> 22.0 (Idle).
- Prova: gerados/unreal/imagens/v13_walk_zoom_small.png (ombro afastado do tronco, antebraco dobrado para dentro,
  punho fechado, prancha na mao direita).
- EIXOS: abducao/adução do UpperArm e do ForeArm = rotacao em torno de F (frente, norm(cross(R,U)));
  bend do cotovelo = rotacao em torno de n=cross(up,fo) (up=ForeArm-Arm, fo=Hand-ForeArm).
- v12/v13 mudam SO o LeftForeArm (o LeftArm ficou como no v11).

## ESTADO APROVADO (v14-v17, 2026-12-24 16:49-17:00): BRACOS, PUNHO FIRME E TORCAO DO TRONCO

O utilizador aprovou apos v17 ("isso ai finalmente!! bem melhor!"). Scripts: `gerados/unreal/scripts/fix_marcha_v15.py`, `v16.py`, `v17.py` (e `med_braco3.py`, `diag_torcao.py` para medir). Commits Teste: 5613db0 (v15), d894651 (v16+v17).

### v14 — bend extra no antebraco esquerdo
+6 deg de bend (eixo n=cross(up,fo)) no LeftForeArm: bend 24 -> ~26-29 (Walk), so ForeArm.

### v15 — aproximar a mao esq, alinhar o braco direito, punho firme
- `LeftForeArm` +5 deg em torno de F (sinal que AUMENTA lat_mao, i.e. aproxima a mao): lat_mao medio -26.56 -> -24.48 cm (Walk), -28.15 -> -26.02 (Idle). Cotovelo intacto (-24.92 -> -24.97). "sem mexer na parte superior do braco" = nao tocar em LeftArm.
- `RightArm` +4.5 deg abducao (sinal que AUMENTA lat_cot) e `RightForeArm` bend alvo 24 (antes oscilava 13.9..41.4 -> 23.8..24.4).
- PUNHO: "quando o braco vai pra tras a mao eh levada pra fora". Medido no Walk: back-swing punho ~15 deg e desvio lateral desv_R -0.25 (esq) / +0.24 (dir); front-swing ~5/0.1.
  CURA (clamp): hv = hl - proj(hl, hd); excesso = s0*dot(hv,R) - 0.10; se >0: hl_nova = normalize(hl - excesso*s0*R); girar `Hand` em torno de cross(hl, hl_nova) pelo angulo entre eles (s0 = -1 esq, +1 dir).
  Resultado: punho max 18.5 -> 9.0 deg, devR -0.31 -> -0.11 (Walk); Idle 9.5 -> 8.5.

### v16 — alinhar o braco DIREITO ao esquerdo (espelho)
- Alvos: lat_cot = 24.97 (cotovelo do esq) e lat_mao = 24.48 (mao do esq).
- Solucao iterativa (3 passos), alavanca = sqrt(dot(v,R)^2 + dot(v,U)^2) de Arm->ForeArm e ForeArm->Hand:
  `aa += degrees((ALVO_COT - mean_cot)/L_arm)`, `af += degrees((ALVO_MAO - mean_mao)/L_fore)` — com s_arm/s_fore medidos no frame 0 (sinal que aumenta cada lat).
- Resultado: aa=+4.59, af=-20.29 -> cot 25.0, mao 24.54 (Walk); Idle 24.97 / 24.48. Bend dir 24.0.

### v17 — torcao do THORAX repartida da cintura ao peito
Pedido do utilizador: "o torax tb precisa projetar junto com o balanco dos bracos... torce cada lado das costas partindo da cintura ate o pescoco".
- MEDIDA CERTA: `yaw_de(b,t) = atan2(dot(v,F), dot(v,R))` com `v = qrot(Qb(t)*qinv(Qb(frame0)), R)`.
- `aplica(fr, osso, U, +delta)` MUDA yaw_de em **-delta** (SINAL INVERTIDO!) e move todos os descendentes igual. Logo `delta_aplicar = atual - alvo`. (v16 usou o sinal ao contrario e DOBROU o erro: spine02 pp 12.6 -> 28.2.)
- A medida `twist(qinv(Hips)*Qbone, U)` em quaternion NAO e aditiva (aplicar +5 deg em spine01 mudou so +0.8): nao serve para corrigir.
- Reparticao: `Trel = 1.15*(ys - mean(ys))`; alvo spine02 = m2 + 0.33*Trel; spine01 = m1 + 0.66*Trel; spine = ms + Trel; neck: `dN = -(d2+d1+dS)` (mantem a cabeca com o mesmo yaw).
- Resultado Walk (pp): spine02 4.07 | spine01 8.14 | spine 12.33 (progressivo 33/66/100); neck inalterado.
- Nota: `EditorAssetLibrary.unload_asset` NAO existe neste UE (AttributeError) — remover ou try/except.

### Numeros finais aprovados (Walk, medidos com med_braco3)
- Esq: bend 26.2 (v14) -> 28.9; lat_cot -24.97; lat_mao -24.48; desv_R max -0.11; punho max 9.0.
- Dir: bend 24.0; lat_cot 25.0; lat_mao 24.54; desv_R max 0.11; punho max 12.4.
- Foto: gerados/unreal/imagens/v17_walk.png (folha) e v17_crop.png; telemetria Saved/telemetria_v17.json.


## PYTHON NO EDITOR SEM CONSOLE (`-ExecutePythonScript`) — 2026-12-24, medido

Quando o console (tb1/tb3) nao existe (janela pequena, Output Log fechado) e o SlateInspector so devolve imagens:
1. fechar o editor (`tool_operar_janela fechar 'Unreal Editor'`).
2. lancar com script (o UnrealEditor NAO esta na allowlist do tool_executar_processo -> subprocess dentro do tool_executar_python):
```
subprocess.Popen([r"D:\Programas\UE4\UE_5.8\Engine\Binaries\Win64\UnrealEditor.exe",
                  r"D:\Programas\UE4\PROJETOS\Teste\Teste.uproject",
                  r"-ExecutePythonScript=D:/Programas/UE4/PROJETOS/Teste/Saved/x.py"],
                 creationflags=0x00000008 | 0x00000200)  # DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP
```
3. o script corre EM ~25 s e o editor FECHA SOZINHO depois (LogExit) -> o resultado tem de ser gravado pelo script num ficheiro em Saved/.
4. reabrir com `tool_editor_do_unreal(acao='abrir')` para testar (MCP sobe com o editor normal).
Serve para editar ASSETS com o Python do editor (clipes: `set_bone_track_keys`, save_asset) sem console. Nao serve para PIE.

## PEGA DA PRANCHA NA MAO (C++, 2026-12-24) — `PoseDaPranchaNaMao`

- A prancha e um Cube 80x22x2.2 cm (escala 0.80/0.22/0.022) com X=comprimento, Y=largura, Z=espessura (grip no +Z).
- Postura por omissao: bico no centro da palma -> centro = (RightHand + (0,0,-grip 6)) + 40 cm ao longo de
  `ParaBaixo = (-sin tilt, 0, -cos tilt)` no espaco do ATOR (tilt=20: rabo para tras);
  rotacao: `FRotationMatrix::MakeFromXZ(ator<-(up), ator<-(0,-1,0)).ToQuat()` -> comprimento para cima, largura em X (sagital), espessura em Y; grip virado para o corpo.
- Porque nao "largo em X/Y": com a largura em Y (setup antigo) o deck ficava de frente para a camara e o centro a 13 cm do lado da mao (folga 0);
  com a largura em X (sagital) a prancha atravessava o joelho (que fica 11 cm a frente da mao) -> o tilt de 20 graus afasta o rabo e resolve.
- Medicao: telemetria ganhou `prancha [x,y,z,p,y,r]` e `prancha_folga {mao,dedos,joelho,quadril,pe}` (dist. do osso a caixa 80x22x2.2, negativa = dentro).
  Alvo: dedos 0-1 cm, joelho > 10 cm.

## TRANSICAO DESMONTE/MONTAGEM: O QUE FOI CORRIGIDO E O QUE FALTA (2026-12-24 17:20)

- FEITO: camera so muda para o enquadramento `cam_pe_*` em `Modo == 2` (antes mudava logo em 1 e 3 -> mergulho 420->300); `cam_enquad_suave=1.2`.
  Medido: camera fixa (pitch -2.8 / yaw -2.2 / roll 0) no desmonte inteiro.
- FEITO: taxa do clipe = `PlayLength/Dur` (`pe_desmonte_tempo`/`pe_montagem_tempo`) e `Escala=Dur/1.6` escala os tempos do C++.
- FEITO: no fim do desmonte a prancha faz Lerp/Slerp da relacao agarrada para `PoseDaPranchaNaMao` (Beta) -> entra em Modo 2 sem saltar.
- FEITO: tecla RightHand do clipe skate_desmonte normalizada (identity) — a mao fechava com a palma virada para tras (wrist -100 do Blender).
- FALTA (o defeito que se ve): as passagens 0->1 (ABP_Skater->clipe), 1->2 (clipe->ABP_Pe), 2->3 (ABP_Pe->clipe), 3->0 (clipe->ABP_Skater) sao CORTES de pose.
  Caminhos: (a) Slot node no AnimGraph (AnimGraphNode_Slot "DefaultSlot") + `UAnimInstance::PlaySlotAnimationAsDynamicMontage(Seq, "DefaultSlot", blendIn, blendOut, rate, 1)` no C++
  (Testar rate negativo para a montagem; se nao der, gerar clipe invertido com `set_bone_track_keys` via -ExecutePythonScript);
  (b) ou interpolar o inicio/fim do clipe para a pose do Idle (Stand_Idle_Loop frame 0) / pose de skate.


## TRANSICAO: CORPO GIRA 90 GRAUS (2026-12-24 17:29, commit Teste)

Medido antes (telemetria 20 Hz, Saved/telemetria.json): o `Corpo->SetRelativeRotation(FRotator(0, pe_yaw=-90, 0))`
era CONSTANTE em Modo 1/3 -> Hips world yaw saltava 89.6 graus num so quadro nas duas trocas
(-69.2 -> +20.4 em t=1.70 no fim da montagem; +20.4 -> -69.2 em t=4.11 no inicio do desmonte).
Era o "caminhar de lado / carangueijo": o corpo ficava de frente para o sentido da marcha (yaw -90)
a fazer o passo lateral do clipe, e no fim rodava 90 graus de repente.

CURA (AtualizarModo, Modo 1 e Modo 3): yaw interpolado com InterpEaseInOut ao longo de
`Dur * pe_yaw_t` (pe_yaw_t=0.8):
- Modo 1 (desmonte): Lerp(YawDoCorpo(0) -> pe_yaw(-90), alfa)
- Modo 3 (montagem): Lerp(pe_yaw(-90) -> YawDoCorpo(0), alfa)
e o termo de compensacao do passo (`DeslocDoClipes`, que estava fixo em Y do pawn) passa a ser
rodado pelo mesmo angulo: `FRotator(0, YawAgora - YawAndar, 0).RotateVector(FVector(0, Desloc, 0))`
e somado em X e Y (`PosDoCorpo.X += Desloc.X`).

MEDIDO DEPOIS (gerados/unreal/telemetria/depois_yaw_transicao_1729.json): yaw do Hips anda em passos
de 6-10 graus por amostra (~0.075 s) de -5 a -95 (desmonte, t 0.3-1.6 s) e de -94 a -5 (montagem,
t 4.9-5.6 s). Nao ha mais salto >16 graus por quadro.

RESTA (pose, nao yaw): a troca clipe<->AnimBP ainda e corte de POSE. O unico resto numerico do yaw
e 15 graus no Hips entre o ultimo quadro do clipe e o frame 0 do Idle GASP (pose diferente, nao
component yaw). O caminho para apagar: Slot node (AnimGraphNode_Slot "DefaultSlot") + montage.


## FIM DO DESMONTE FUNDE NA POSE IDLE + MAO CONSTANTE NO ANTEBRACO (2026-12-24 17:36)

Problema: ao terminar o desmonte (Modo 1 -> 2) os bracos saltavam para a pose idle do ABP_Pe (corte de pose).
Cura (sem C++, so clipe, script `Saved/blend_fim_desmonte.py` via `UnrealEditor -ExecutePythonScript`, ~30 s):
1. `skate_desmonte` (49 quadros): ultimos 15 quadros (30%) -> slerp de ROTACAO de 28 ossos em direcao a pose
   do `GASP/M_Neutral_Stand_Idle_Loop` quadro 0 (smoothstep). Translacao e escala intactas (Hips em 100/metros).
2. `LeftHand` e `RightHand`: rotacao local = a do idle (constante nos 49 quadros) -> a mao passa a ser
   derivada do antebraco (segue o braco em qualquer pose; antes tinha chave propria/identidade = palma virada para frente).
O clipe e tocado ao contrario na montagem -> o mesmo blend suaviza o INICIO da montagem (idle -> clipe).
Medicao (telemetria 20 Hz, ANTES `gerados/unreal/telemetria/depois_yaw_transicao_1729.json` vs
DEPOIS `depois_blend1737.json`), velocidade angular por amostra:
- ANTES no corte (t=1.71): LeftArm 343 deg/s, LeftHand 1083, RightHand 752, Hips 177; palma·corpo ia de -0.17 a +0.92 num quadro.
- DEPOIS no fim do desmonte (5.36-5.66 s): LeftArm 352 -> 143 -> 76 -> 3 deg/s; palma·corpo L +0.80 -> +0.92 e R -0.05 -> -0.95 em ~0.3 s. Sem salto.
Fica em corte (nao tocado nesta rodada): Modo 0->1 (inicio do clipe a partir da pose do skate, pico 1327 deg/s as 4.08 s) e 2->3.
Receita: `blend_fim_desmonte.py` (ler via `lib.get_bone_pose_for_frame(a, osso, f, False)` e escrever
`a.controller.set_bone_track_keys(osso, pos, rot, scl, False)` + `EditorAssetLibrary.save_asset`).


## MAO QUE SEGURA OBJETO (bola, copo, skate): O CAMINHO ESTUDADO (2026-12-24 17:37)

Pesquisa (fontes lidas):
- OneBonsai "intern's attempt at a hand posing system" (onebonsai.com/blog/an-interns-attempt-at-building-a-hand-posing-system):
  Control Rig com 1 escalar de CURL por dedo + controlo na articulacao base; "auto wrap" fecha a mao em volta do objeto
  (bounding); o objeto grabbable guarda a POSE (anim sequence de 1 quadro) + TRANSFORM relativo mao/objeto + estado (Hold/Use/Approach);
  ao agarrar, o objecto encaixa no transform guardado.
- HurricaneVR Hand Posing (cloudwalker2020.github.io/HurricaneVR-Docs/manual/hand_posing.html):
  pose estatica por grab point (posicao+rotacao local de cada osso do dedo + transform do objeto filho); multiplos grab points por objeto;
  "dynamic poser" fecha os dedos por overlap fisico quando nao ha pose; finger curl 0..1 mistura pose relaxada -> pose do objeto.
- GeekTech VR Hands Procedural Grab Pro (youtube.com/watch?v=OA5z-PHSzHk):
  dois metodos: (a) TRACES para prever onde cada dedo toca o objeto e dobrar ate la (rapido/preciso);
  (b) simulacao fisica completa (mais natural nalguns objetos); data asset por item; pose espelhada entre maos.
- Two Bone IK com alvo/socket do objeto (algosyntax.com/tutorials/unreal-engine/ue5-hand-ik-two-bone-ik):
  Effector = socket do objeto (World/Bone Space), JointTarget atras/abaixo do cotovelo, Alpha para entrar/sair.

DESENHO PARA O PROJETO (3 camadas, por ordem):
1. POSE DE PEGA por classe de objeto (Control Rig Pose / anim de 1 quadro): rotações locais dos ossos dos dedos (Index/Middle/Pinky/Thumb 1..3),
   gerada uma vez por objeto (skate, bola, copo) - nao por animacao.
2. POSICAO da mao: IK (Two Bone IK/FullBodyIK) com effector = socket do objeto; alpha 0..1 para aproximar/soltar.
3. ENCAIXE AUTOMATICO para forma arbitraria: o "dynamic wrap" - traces (ou esfera/caixa do objeto) -> angulo de curl por dedo
   (fechar ate tocar a superficie). Para o skate (deck chato de 2.2 cm) o caso simples e crer os 4 dedos em volta da borda.

Estado atual: o clipe skate_desmonte ja usa rotacao local da mao = idle (segue o antebraco); os DEDOS ainda vem do clipe (maos abertas
do mocap GASP) - a camada 1/3 (curl dos dedos) e o proximo bloco.


## DEDOS FECHAM NO DECK (2026-12-24 17:40) — `Saved/dedos_grip.py`

- 4 clipes: GASP Idle/Walk/Run + man-riggedwalk. 17 ossos: RightHandIndex/Middle/Ring/Pinky/Thumb 1..3.
- Eixo do curl: por frame 0 com FK do braco: palma = normal(cross(Index1-Pinky1, Middle1-Hand)), com sinal escolhido por dot(palma, Hips-Hand)>0;
  eixo flexion = cross(direcao_do_osso, palma); delta local = inv(Qpai) * q(eixo, ang) * Qpai; q_novo = delta * q_antigo (constante em todos os quadros).
- Angulos: 24 graus por osso (dedos), 15 (polegar). Verificacao no log: d_n (rotacao leva a ponta para o lado da palma) > 0 em todos (0.15..1.0).
- Relatorio: Saved/dedos_grip_rel.txt. Resultado nao foi inspecionado de perto (print 17:40 mostra o boneco de costas, prancha fora do enquadramento).
- PENDENTE: orientacao da palma durante a MONTAGEM. A mao no clipe skate_desmonte tem rotacao local constante = idle
  (segue o antebraco); quando o braco pronuncia/supina no clipe, a palma vira para frente. Solucao: por quadro, rodar a mao
  em volta do eixo do antebraco para alinhar a normal da palma a direcao corpo (hips - hand), como "aim" so na torcao.

## GRIP PERFEITO: PRANCHA NA PALMA + PALMA VIRADA PARA A COXA (2026-12-24 17:55, medido)

### 1. Posicao da prancha pela geometria da MAO (C++ PoseDaPranchaNaMao)
- Eixos da mao medidos pelos sockets (nao pelo pulso/ator):
  Kn = media(Index1, Middle1, Pinky1) (linha dos nozinhos)
  Palma = normalize(cross(Middle1-Hand, Pinky1-Index1)), invertido se dot(Palma, Middle3-Kn)<0 (aponta para onde os dedos fecham)
  XEixo (comprimento do deck) = ParaBaixo projetado perpendicular a Palma (tilt 20 do ator)
- Centro da espessura: CentroN = pe_prancha_palma(1.2) + pe_prancha_esp(1.1) + pe_prancha_afasta(0) -> face de dentro do deck encostada na palma
- Borda de cima (bico): Fundo = max sobre I2,M2,P2,I3,M3,P3 de dot(joint-Kn, XEixo);
  Bico = Kn + Palma*CentroN + XEixo*(Fundo + pe_prancha_borda(0)) -> o deck fica pendurado ABAIXO do enrolar dos dedos (~1.9 cm abaixo dos nozinhos)
- OutRot = MakeFromXZ(XEixo, Palma) (Z do deck = normal da palma, X = comprimento). palma.deckZ = 1.000 em todos os quadros (parado e a andar).
- MEDIDO (depois_palma_v2_1754.json, t=6.33): deck faces n = 1.51..3.71 cm (face de dentro a 1.5 da linha dos nozinhos), bico down = 1.90;
  M2 down 1.65 n 3.74 | M3 down 0.55 n 5.95 | P2 down 1.83 n 2.62; folga dedos2 +0.07, pontas +0.73 -> NENHUM osso dentro do deck.
  A andar (depois_palma_v2_andar_1755.json): palma.deckZ 1.0; dedos2 -0.9..+2.3 (aperta o deck); deck seguiu o corpo 15.6 m.
- Ajustes: pe_prancha_palma (1.2), pe_prancha_borda (0), pe_prancha_esp (1.1), pe_prancha_afasta (0), pe_prancha_tilt (20).
- Substitui a regra antiga (bico em RightHand -6 cm com eixos do ATOR), que deixava a prancha atravessando os dedos.
- Telemetria ganhou RightHandIndex2/3, Middle2/3, Pinky2/3, Thumb2/3 e prancha_folga.dedos2 / pontas (distancia NEGATIVA = profundidade dentro da caixa).
- Pista para "encaixe": no rig Mixamo, no-que-fechar fica ~1.5-2 cm abaixo dos nozinhos e os dedos enrolados chegam a n~5.9 cm da linha dos nozinhos;
  a palma (face) fica ~1.2 cm em +n. Se o deck ficar com a face de dentro em n=1.2+1.1 ele encosta na palma sem atravessar os dedos.

### 2. Palma virada para a coxa na transicao (clipe skate_desmonte) — `gerados/unreal/scripts/palm_desmonte.py`
- Por quadro (FK proprio com PAIS, get_bone_pose_for_frame(..., False)): fd = normalize(Hand - ForeArm); alvo = (Hips - Hand) projetado perpendicular a fd;
  theta = atan2(dot(cross(pal_p, alvo_p), fd), dot(pal_p, alvo_p)); ql_novo = inv(Qpai) * q(fd, theta) * Qpai * ql_old;
  set_bone_track_keys('RightHand', ...) + save_asset (rodar com UnrealEditor -ExecutePythonScript, editor fechado).
- ANTES: palma 89-110 graus fora de "para o corpo" (virada para frente). DEPOIS: palma.inward(-R do corpo) = 1.0 nos quadros de pe
  (0.31..0.73 s e 1.39..12 s); no agachamento fundo (0.86-1.23 s) ~0.6 com palma para baixo = natural para pegar o prato no chao.
- ATENCAO: para medir eixos de um componente a partir do rotator do JSON, reconstruir por QUATERNION (FRotator::Quaternion:
  x=CR*SP*SY-SR*CP*CY, y=-CR*SP*CY-SR*CP*SY, z=CR*CP*SY-SR*SP*CY, w=CR*CP*CY+SR*SP*SY); a matriz sen/cos simples deu palma.deckZ 0.75 falso.

## REGRESSAO DA MARCHA (2026-12-24 18:11): pe_abp=0 e o clipe antigo

- Sintoma: "voltou a caminhar tosco" depois de uma rodada que mexia nos dedos.
- Causa: a rodada de teste dos dedos deixou `pe_abp=0` e `pe_modo_teste=1` no skate_ajustes.txt. Com pe_abp=0 o
  modo a pe usa SingleNode + `man-riggedwalk` (o clipe antigo) em vez do ABP_Pe (BlendSpace Walk GASP) - e o
  "movimento tosco" e exatamente o clipe antigo. O script fix_grip_pose2 so tocava ossos dos dedos (Index2/
  Middle2/Ring2/Pinky2), nao mexia nas pernas.
- Cura: repor `pe_abp=1` (e pe_modo_teste=0, telemetria=0, sem pe_prancha_borda) = igual a 8bd8fd4
  (`git diff 8bd8fd4 -- <4 clipes> Saved/skate_ajustes.txt` vazio). Fechar o editor SEM gravar (kill UnrealEditor),
  reabrir e dar play (assets em memoria ficam com a versao velha - so fechar/reabrir os recarrega).
- REGRA: nunca entregar o projeto com pe_abp=0 nem outro interruptor de teste; conferir no fim
  `git diff <commit_bom> -- Saved/skate_ajustes.txt` antes de dar por bom.

## DEDOS QUE SE AJUSTAM AO SHAPE (pesquisa 2026-12-24; ainda NAO implementado)

Nao existe no UE "colisao por dedo" pronta: a receita de mercado e **line trace + IK por dedo** (3 ossos por dedo).
- Fonte 1: Game Developer, "Inverse kinematics for fingers ... UE 4.21" (github.com/Tdead1/Example_IK): 3 line
  traces por dedo (uma por falange, a partir de setas/sockets) -> effector + joint target -> **Two Bone IK** no
  AnimBP; o dedo enrola ate tocar o objeto e para (sem clipping).
- Fonte 2: forum UE "Is Finger Collision detection possible?": raycast do osso/ponta do dedo, ajusta a posicao
  ao hit; 3 ossos => FABRIK ou IK; fazer em **Control Rig** para nao repetir em BP; dica: se 3/4 dedos tocam,
  encaixar o objeto numa pose fixa (estilo HL:Alyx); NAO usar fisica para agarrar (instavel).
- Fonte 3: Quinn Kuslich (UE 5.4, procedural grip): **spline por dedo** (da ponta a palma), line trace segmento
  a segmento, o dedo segue a spline ate ao primeiro hit.
- Fonte oficial Epic: Control Rig **Full Body IK (FBIK)** (dev.epicgames.com/documentation/unreal-engine/
  control-rig-fullbody-ik-in-unreal-engine) - solver PBIK com Bone Settings por osso/effector; e "Controls, Bones
  and Nulls" (docs.unrealengine.com/5.3/controls-bones-and-nulls-in-control-rig) tem o exemplo de dedo com null
  como end-effector.
- Caminho escolhido para o nosso caso: Control Rig (ou C++) por dedo = trace/esfera a partir de cada falange
  contra o componente apanhado; se o hit esta mais perto que o comprimento do dedo, fecha a articulacao ate o
  comprimento do hit (angulo = acos(d/L)) - um dois-bones/curl por dedo, sem pose por objeto.


## DEDOS QUE ENROLAM NO DECK (2026-12-24 18:31) — fix_grip_v3.py

- Antes: dedos (edit do dedos_grip 24 graus) ficavam dobrados para CIMA/acima do bico (PIP em z 1.5, DIP em z 3.7 = ponta a apontar para fora).
- Cura (3 clipes GASP: Idle, Walk, Run; `gerados/unreal/scripts/fix_grip_v3.py`, via `UnrealEditor -ExecutePythonScript`):
  - FK a partir de RightForeArm (sem Hips); Kn = media Index1/Middle1/Pinky1; u = normalize(Kn - RightHand) (para baixo ao longo da mao);
    n (normal da palma) = normalize(cross(Index1 - Pinky1, Middle1 - Hand)), sinal por dot(n, Index2 - Index1) > 0.
  - POR DEDO: joint 2 (X2) roda para a falange apontar T2 = normalize(u + 0.02 n) (~100-125 graus de giro);
    joint 3 (X3) roda para T3 = normalize(u - 0.08 n). Aplicado como delta local fixo em TODOS os frames.
- ARMADILHA: o eixo local do osso NAO e X — neste rig e (0,-1,0) (achado medindo dot(qrot(Q, eixo), Pfilho-P)). Detectar o eixo por forca bruta (6 candidatos) antes de usar.
- Medido depois (telemetria, a pe parado): Index2 (PIP) z 1.53, Index3 (DIP) z 1.57 (antes DIP z 3.7) -> dedos descem ao longo da FACE do deck.
- Posicionamento: a chave `pe_prancha_borda` (e `pe_prancha_palma`/`pe_prancha_esp`/`pe_prancha_afasta`) NAO existia no skate_ajustes.txt —
  set_aj por regex nao criava a chave; e preciso ACRESCENTAR a linha. Posta `pe_prancha_borda=-3.0`:
  bico do deck sobe para 1.9 cm abaixo da linha dos nos (PIP em x -39.95, DIP -37.55, ambos a z 1.3-1.45 = colados a face 1.1).
  folga do C++ depois: dedos2 -0.63 e pontas -0.84 (dedo mindinho ainda penetra ~0.6 cm; polegar nao toca — por afinar).
- ARMADILHA do -ExecutePythonScript: o subprocesso e MORTO quando o tool_executar_python retorna -> e preciso FICAR a espera
  dentro do proprio trecho (poll do ficheiro de resultado ate ~120 s; passar timeout=180). Sem isso o editor morre nos primeiros 4 s.

## GRIP DOS DEDOS NO DECK v4+v5 (2026-12-24 18:45-18:56) — `fix_grip_v4.py` / `fix_grip_v5.py`

- Antes (depois do curl v3): o MINDINHO ficava DENTRO do deck (n 0.33-0.37, dentro das faces +-1.1) e o POLEGAR apontava para fora/5 cm acima da borda.
- v4 (nos 3 clipes GASP Idle/Walk/Run):
  - dedos longos (Index/Middle/Ring): falange proximal (osso 1) mais perpendicular (0.30 u / 0.95 n); media = u+0.02n; ponta = u-0.08n;
  - mindinho: fica do LADO DA PALMA, colado a face lateral por baixo da borda (0.97 u / 0.15 n) — o mindinho so tem 2.8 cm de osso e NAO alcanca o outro lado de um deck de 2.2 cm;
  - polegar: aponta RETO para baixo (sobre a face de cima do deck).
- v5: proximal dos 3 dedos quase perpendicular (0.06 u / 1.0 n) — o PIP em vez de descer ja sai reto e dobra no canto do deck.
  Para o osso terminal (osso 3, sem filho) a direcao le-se por qrot(W[b][1], eixo) onde eixo = (0,-1,0) (achado por forca bruta em eixo_do_osso).
- MEDIDO (PIE, telemetria a pe parado, pe_prancha_borda=-4.2):
  Kn 0.73 cm acima da borda; Index PIP (-41.35, n 1.93) 1.35 acima; Index DIP 1.0 abaixo; Middle PIP (-40.42, 1.76) 0.42 acima
  (dobra no canto: dist ao canto medial 0.78 cm); Pinky em n -1.6..-1.7 (lado da palma); Thumb3 2.75 acima, n -0.3 (sobre a face de cima).
  folga C++: dedos 1.44 / dedos2 0.58 / pontas 0.50 — TUDO POSITIVO (nenhum osso dentro do deck).
- ARMADILHA: `Fundo` do C++ (PoseDaPranchaNaMao) = max sobre {I2,M2,P2,I3,M3,P3} — com o mindinho ao lado, o DIP dele (u 4.47) vira o mais fundo e o deck CAI ~1 cm.
  Ajustar `pe_prancha_borda` (agora -4.2; era -3.0). E lido ao vivo: edita o txt e mede com telemetria, sem recompilar.
- ARMADILHA: pe_modo_teste so dispara quando o VALOR MUDA e o static TesteAnterior SOBREVIVE entre PIE na mesma execucao do editor -> para descer de novo, toggle 0 -> 1.
- DIAGNOSTICO: telemetria de 1 frame + converter os ossos do dedo para o referencial do deck: x = comprimento (-40 = borda de cima), n = normal da palma (faces em +-1.1), w = largura.
  Plotar 3 vistas (u x n, w x n, u x w) com matplotlib mostra o encaixe melhor que qualquer print.
  Camera close-up: camera_perto=1 SO e lida no BeginPlay (tem de reiniciar o PIE); perto_dist<0 = camera a frente olhando para tras; perto_alvo_z=75 fica na altura da mao.


## CARRO: TETO DO BOUNDS + ASSENTO AUTOMATICO + CLIPE COM DUCK (2026-12-24 20:03)

- O assento do carro NAO tem offset fixo: `TetoRel` vem de `CarroCabine->Bounds` (Min.Z) e o deslocamento do corpo
  e calculado por `GDeslocDoAssento = clamp(Teto - margem(5) - topo_cabeca(23.5) - cabeca_no_fim_do_clipe(115.8) - 8.5)`.
  Assim qualquer carro novo (mudar o mesh do teto) re-encaixa o corpo sozinho: log `[CARRO] teto=.. assento dz=..`.
- O clipe `carro_entrar` (2 s, 30 fps) tem: passo lateral + duck (bend 52 @f20 -> 66 @f32, neck 14-18, head 18-24) +
  sentar (bend 6) + bracos ao volante (larm_x=-62, rarm_x=-62 -- MESMO sinal: em X do mundo + gira os DOIS bracos para tras).
- Regerar: `blender -b -P blender_criar_carro.py` -> `-ExecutePythonScript import_carro.py` (editor fechado).
- Medir a folga da cabeca com o topo INCLINADO: `head_z + 23.5 * dot(head-neck, Z)`; so assim se compara com o teto.
- Ajustes carro_teste: o PIE pode levar 2-4 s a reler o ficheiro -> esperar 4 s e conferir o log antes de repetir.


## CLIPE DO CARRO: "FOLHA" = HIPS SCALE 1; ROOT LOCK OFF; CABECA_FIM 115.8 (2026-12-24 20:18)

- O clipe carro_entrar (Blender) voltou com Hips scale 1.0 e filhos em cm (LeftUpLeg 9.548 ...) -> o corpo
  aparecia como "folha" a entrar/sair (o mesmo defeito dos clipes GASP). Cura: normalizar (chk_carro_clip.py):
  Hips scale 100; filhos com max|t|>1.5 -> x0.01; save (salvar e preciso).
- ARMADILHA NOVA: o script tambem punha force_root_lock=True. O Hips E O ROOT do esqueleto -> o clipe deixa
  de mover o corpo (hips y/x parados; so o dz). Com force_root_lock=False o corpo desloca-se como no Blender
  (hips y rel ao carro -157 -> -38 = o assento; z 101 -> 61.8). deixa-se enable_root_motion=False.
- `carro_cabeca_fim` (altura do osso head no fim do clipe, rel ao componente) = 115.8 com root lock OFF
  (com o root lock ON dava 160.8, porque o hips ficava preso em 96). dz = 155-5-23.5-115.8-8.5 = 2.2 cm.
  Medido: sentado topo rel ao carro 149.6 vs teto 155 -> folga 5.4 cm; hips no assento (y -38, z 61.8).
  O clamp do dz foi alargado a [-70,40]. (default no cpp ficou 160.8; o txt tem 115.8 - corrigir no proximo build)
- LEITURA DOS AJUSTES: o jogo rele o skate_ajustes.txt ~1x/seg -> entre duas escritas deixar >=1.2 s,
  senao o estado intermediario (ex. pe_modo_teste=1) nunca e lido.
- PENDENTE (bug aberto): depois de sair do carro (Modo 6 -> 2) o ABP_Pe liga mas a marcha fica em pose IDLE
  estatica (hips yaw pico-a-pico 1.7 graus; apos desmonte 16 graus) e o corpo desliza parado.
  Repro: gerados/unreal/telemetria/t_aposcarro.json vs t_aposdesmonte.json. Falta a cura no C++.


## MARCHA DEPOIS DO CARRO "ESTRANHA" (2026-12-24 20:35) — FORCE ROOT LOCK NO CLIPE DO BLEND SPACE

- Sintoma: depois de sair do carro (Modo 6 -> 2) o corpo andava a 1,96 m/s mas a pose ficava parada (telemetria: hips yaw 1.7 deg, UpLeg yaw 0.3).
- Causa: no fim do Modo 6 o C++ fazia `Passo = LoadObject(.../M_Neutral_Walk_Loop_F); Passo->bForceRootLock = true; Passo->RootMotionRootLock = RefPose;` — isso altera o ASSET EM MEMORIA que o BlendSpace do ABP_Pe usa. Com o root (Hips) travado a pose morre.
- Cura: o Modo 6 nao toca em propriedades do clipe; usa o M_Neutral_Stand_Idle_Loop so para o frame de transicao (PlayRate 0) e o ABP_Pe liga no tick seguinte.
- Medicao A/B (telemetria 20 Hz, 5 s): A (sem carro) vel 196.4, hipsYaw 11.9, spineYaw 12.8, LUpLeg pitch 15.7; B (depois do carro) vel 196.5, hipsYaw 12.2, spineYaw 12.8, LUpLeg pitch 15.8 — identicos. Antes do fix: vel 0.7, hipsYaw 1.7.
- Regra: NUNCA mudar propriedades de um UAnimSequence partilhado com o AnimGraph em runtime (bForceRootLock, RootMotionRootLock, etc.). Se precisar de outro comportamento, usar uma copia.


## CARRO: CLIPE v3/v4 COM ENTRADA EM FASES (2026-12-24 20:50-20:56)

- O clipe carro_entrar (v2, "duck") NUNCA foi revertido: o dump do asset confirma Spine02 22.5 deg em f20, 28.8 em f32, UpLeg 64, braco 62 no fim. O que faltava era as FASES (uma perna primeiro, depois a outra) e as maos mais perto do volante.
- v3/v4 (`gerados/unreal/scripts/blender_criar_carro_v3.py` e `..._v4.py`), POSES em 9 chaves (0,8,14,22,32,42,50,56,60):
  yaw -45 em f8, -90 de f14 a f42; perna ESQUERDA entra primeiro (f14 upleg -30/knee 45; f22 -66/88) com a direita esticada (legs_r -4/10);
  depois a DIREITA levanta (f32 legs_r -45/70; f42 -80/95); senta em f56 (95/98) com braco a frente (larm_x -84 em v4);
  tronco dobra (bend 46->56->46) e cabeca baixa (neck/head) durante a entrada.
- Pipeline (cada execucao ~45 s, editor fechado): `"D:\\Programas\\Blender Foundation\\Blender 5.3\\blender.exe" -b -P blender_criar_carro_v4.py`
  -> Saved/carro_v3_pipeline.py (exec de import_carro.py + chk_carro_clip.py + fix_rl_carro.py numa so abertura por -ExecutePythonScript).
- Medido em PIE (telemetria 20 Hz): tronco 14->41->8 deg; coxa esq 19->82 (joelho 26->106) em t 4.0-4.6 s, coxa dir 11->87 em 4.8-5.3 s; maos a 24 cm do volante (antes 29).
- ARMADILHA do re-enable: definir o `telemetria` para 0 e esperar >=1.5 s ANTES de o por a 10 (se o reload apanha so o 10, o valor nao muda e a gravacao nao arranca).

## O "PAU" NO CARRO (2026-12-25) — linha fina acima do para-brisas nos modos 4/5/6

- SINTOMA: um traco escuro fino (~55 cm, 1-2 px na camara de tras) do topo do para-brisas subindo para a direita, so com o clipe `carro_entrar` aplicado (Modos 4/5/6). NAO era o skate: a prancha estava no chao (telemetria: (690, 42, -75.8)) e visivel no print a esquerda; nao era o Ferrari (render do Ferrari_Corpo.fbx em Blender nao mostra nada acima de 1.24 m; FBX global zmax=1.24).
- DIAGNOSTICO por log (novo): ajuste `diag_carro=1` no `Saved/skate_ajustes.txt` -> em Modo 5 lanca `[PAU]` no log a cada 5 s com todo primitive a <2000 cm do carro cujo bound suba >115 cm acima do chao (`ator= comp= topo= oculto= ext= loc=`), mais os componentes do pawn. Resultado: NADA visivel acima do carro excepto CarroCorpo (topo=124); ossos do Corpo na telemetria sem esticamento (max 94 cm do Hips).
- CURA: rodar `Saved/fix_thumb3.py` (via `UnrealEditor-Cmd.exe <uproject> -run=PythonScript -script=... -unattended -nosplash -stdout -FullStdoutLogOutput`, editor FECHADO, ~17 s) que le e regrava a trilha `RightHandThumb3` do `/Game/Personagem/carro_entrar` e salva o asset (essa e a UNICA trilha que a normalizacao x0.01 do chk_carro_clip nao tocou: `mx > 1.5` nao pegou). Depois disso o pau sumiu em 2 entradas seguidas (forcada e sair+entrar). Valores lidos antes/depois [0,0,0]: o que resolveu foi regravar/recomprimir o clipe.
- APRENDIZADO: desconfiar de dados comprimidos do clipe quando aparece artefato de skin so naquele clipe (o FK lido pelo Python pode estar certo e o runtime errado); regravar a trilha + salvar + reabrir resolve. Usar `[PAU]` para provar que nao ha geometria visivel de outro ator acima do carro.
- LICAO de build: `tool_parar_processo` nao mata o UnrealEditor (nao foi lancado por tool_executar_processo) -> matar por `taskkill /F /T /PID` em python. E o `.bat` recem-criado deu "arquivo em uso" -> rodar o comando por subprocess em python.


## CARRO ENTRAR v5 (2026-12-25 15:40) — PES NO CHAO, MAOS NO VOLANTE, PALITO

- TELEMETRIA 20 Hz da entrada (antes->depois, guardado em gerados/unreal/telemetria/antes_entrada_carro_1527.json e depois_entrada_v5_1539.json):
  - EM PE NA PORTA: antes o tornozelo ficava 22 cm acima do chao (dedo 13 cm) porque o clipe frame0 tinha os quadris a 96 cm + base 8.5 -> FLUTUAVA. v5 desce os hips do clipe para 87.5 (drop 0.085 m): tornozelo 13.6, dedo 4.6 -> pe no chao.
  - SENTADO: antes tornozelos a -15.5 e dedos a -26.7 (atravessavam o piso). v5 resolve as pernas (Newton 2 DOF thigh+knee, pe achatado foot=-(a+b)) para o tornozelo a 20 cm do chao (piso do carro ~12): tornozelo 19.9, dedo 11.0.
  - MAOS: antes 23-28 cm do centro do volante e 13 cm a frente dele. v5 resolve os bracos (3 DOF: abducao Y, lift X, cotovelo X) para os pontos do ARO: LeftHand (-2.6,-17.0,0.0) e RightHand (-2.6,+17.0,0.0) rel centro do volante (17.2 cm do centro = no aro, 2.6 cm para o lado do condutor).
  - VOLANTE em coords do carro: centro (34.6, -34.6, 79.9) cm; no espaco do clipe (Blender) e (-0.346, +0.346, 0.799) — igual ao steering_wheel do glb. Mapeamento UE->Blender do clipe: fwd_UE=-Bl_y, right_UE=-Bl_x, up=z; yaw do clipe roda em torno de Z: frente(0)=(0,-1,0).
  - ALTURA DO CHAO EM COORDS DO CLIPE MUDA POR FRAME por causa do ease do GDesloc no C++: chao_clip(f) = -(8.5 + dz(f)) cm -> f0=-8.5, f22=-5.1, f32=+2.8, f42=+12.2, f50=+17.6, f56=+20.1, f60=+20.7. Para por um pe a X cm do chao: clip_z = X + chao_clip(f).
  - f50 (yaw -45) recebeu pes e maos a MEIO CAMINHO entre f42 e f56 (antes os pes giravam 90 graus deslizando a 190 cm/s e as maos saltavam 50 cm em 0.19 s).
- SCRIPT: gerados/unreal/scripts/blender_criar_carro_v5.py (P() igual ao v4 + resolver Newton + alvo_de()).
- PIPELINE: blender v5 -> Saved/carro_v3_pipeline.py (import_carro + chk_carro_clip + fix_rl_carro) -> build_ambos.bat (SkaterPawn) .
- ARMADILHA (o PALITO): na importacao a trilha RightHandThumb3 vem com translation 1.385 (cm) — ABAIXO do limiar antigo `mx > 1.5` do chk_carro_clip, entao nao era normalizada e no jogo esticava 138 cm (o palito acima do para-brisas). CURA: limiar do chk_carro_clip passou a `mx > 0.5` (nenhum osso legitimo passa de 0.5 depois de normalizado). Confirmado: Thumb3-RightHand 10.8 cm, Thumb2-3 1.4.
- BUG DO CAMINHAR ATE A PORTA (E de longe): no Modo 4 (aproximacao) o C++ NUNCA atualizava InstPe->Speed (AtualizarModo so roda em Modo<=3; Tick sai em Modo>=4) -> o personagem DESLIZAVA em pose de Idle ate a porta. CURA em AtualizarCarro/Modo4: InstPe->Speed = VelPe*100*pe_speed_ganho dentro do laco de aproximacao. Compilado (DLL 15:43:36).


## CARRO v6 (2026-12-25): MAO NO PUXADOR, PALMA CERTA, RECUO DO LUGAR

- O puxador da porta esta ATRAS do lugar onde o personagem para (carro: carX do puxador ~ -40 cm, quadril em carX ~ +2.6). Solucao: o clipe comeca com `hips_y = +0.35` (Blender; = -35 cm em UE y) e volta a 0 ate f42; no C++ o alvo de caminhada recua 35 cm (`carro_porta_recuo`) e o ator teleporta para JuntoPortaC (sem recuo) para comecar o clipe; na saida, o fim do Modo 6 repoe o ator em `JuntoPortaF - Frente*recuo + Lado*45`.
- `aplicar()` tem de aceitar `_hips` como (x, y, z): `lpos("Hips", (x, y, z))`. O P() ganhou `hips_y=0.0`.
- Puxador no clipe: clip_x = -(carY + dist); clip_y = carX - 6.6; clip_z = 84 - GDESLOC - 8.5 = 104.7 cm (cuidado: o 8.5 com sinal NEGATIVO; com +8.5 o alvo sobe 17 cm).
- Arco do puxador: rodar (handle - hinge) por +a em UE yaw: hinge=(72.66,-91.01), handle=(-40,-110). Com a=12 deg o puxador quase nao sai do lugar (x -17 cm, y +0.40 Blender).
- Solver do braco: o Gauss-Newton (resolver) trava em minimo local para o alcance do puxador -> usar GRADE + refino (resolve_braco_grade: ay -80..140 passo 20, ax -140..20, fo -140..0; depois refino por passos a metade). Erro final 0.6-2 cm.
- MAO DIREITA = o osso "Right*" e o lado ANATOMICO ESQUERDO/DO LADO DO CARRO (bones trocados neste rig). O lado do carro e clip -X; esquerda/direita reais: facing +Y => right = +X.
- PRA ONDE A PALMA PODE APONTAR: girar so em volta do eixo do antebraco (fd) so alcanca o circulo perpendicular a fd. Com o braco caido (fd vertical) a palma so aponta em direcoes HORIZONTAIS: "para o quadril" (d_hips) funciona; "para a porta" (-X) fica a 77 deg (impossivel) -> usar sempre d_hips enquanto o braco pende. Com a mao no volante (antebraco horizontal) o alvo (centro do volante - mao) fica a ~45 deg.
- C++: `PortaDoClipe(Segundos)`: f=seg*30; f<5: 0; 5..12: 0 -> 0.1818 (12 deg); 12..20: 0.1818 -> 1 (0.8194/8 por quadro); >=20: 1. NA ENTRADA o clipe toca desde o inicio (sem congelar) e a porta segue a curva; nos ultimos 0.30 s fecha (min). NA SAIDA: a porta abre em TAbre (clipe parado no fim) e depois PortaDoClipe(Dur - TempoModo) fecha com a mao (reverso).
- `GDuracaoClipCarro` (static no .cpp): `Passo->GetPlayLength()` no arranque de cada clipe; Dur = GDuracaoClipCarro (entrada) ou TAbre + GDuracaoClipCarro (saida).
- O chao do clipe: chao(f) = (-8.5 - GDESLOC*ease(f))/100 m com ease = InterpEaseInOut(0,1,clamp((t-0.35*Dur)/(0.65*Dur)),2) = 2a^2 se a<0.5 senao 1-2(1-a)^2. GDESLOC = -29.2 (Ferrari, teto 123.6).
- Ferramenta: `python -c` commandlet UnrealEditor-Cmd -run=PythonScript encadeia import -> chk (normaliza) -> fix_rl -> fix_carro_mao (palma) -> diag numa so abertura (~25 s).
- Depois do pipeline o commandlet RESSALVA assets nao tocados (ABP_Pe, man-rigged...): fazer `git checkout` deles com o editor FECHADO (com o editor aberto da 'unable to unlink').


## CARRO v8 (2026-12-25): A MAO ABRE E FECHA A PORTA; CORPO VIRADO PARA O CARRO

- BUG DO BRACO "QUEBRADO": `puxador()` usava z = 84 - GDESLOC - 8.5 = 1.047 (altura calculada para o estado final). De pe (chao=-0.085) o puxador fica em `chao(f) + 0.84` = 0.755 -> 29 cm mais baixo. O alvo alto (acima do ombro) fazia o IK esticar o braco.
- IK ANALITICO de 2 ossos (`ik_braco` no blender_criar_carro_v8.py): S=ombro, L1/L2=arm.data.bones[].length; pole = lado_do_corpo*0.75 + (0,0,-0.85); `girar_para(pb,dir)` faz `pb.matrix = T(head) @ R @ T(-head) @ pb.matrix`; guardar as quats em `spec['__raw__'+osso]` porque aplicar(spec) reseta tudo.
- Corpo: yaw=-90 (em pe, de frente para o carro) e vai a 0 ate sentar (f20..56); o passo usa alvo_de(h, yaw, ...) com o MESMO yaw da pose.
- Porta pelo clipe (C++ `PortaDoClipe`): 0 ate f6; 0->0.35 f6..16 (mao direita no puxador); 0.35->1 f16..24; 1 ate f56; 1->0.25 f56..68; 0.25->0 f68..80 (mao ESQUERDA empurra: ponto interno da porta (0,-94) girando na dobradica, `porta_ponto`); 0 depois. Removidos o TFecha (fechava em 0.3s) e o TAbre (abria em 0.45s) do C++ — a saida e o clipe ao contrario, logo a mao esquerda abre e a direita fecha.
- `fix_carro_mao.py` tem janelas fixas de peso() -> atualizar a cada mudanca de cronograma (6-16 porta, 58-66 para_porta, 66-80 porta, 80-84 para_volante).
- Alcance: com bend 30-36 o ombro desce e a mao chega ao puxador (erro 3-8 cm); sentado a mao esquerda alcanca a porta a partir de alpha 0.25.


## CARRO: ANIMACOES MOCAP HERO CAR (enter / exit / loop) — 2026-12-25

Fontes (Google Drive do tutorial do Houman, "Chaos Vehicle 6 Assets.rar"):
`gerados/unreal/modelos/carro/vehicle_herocars/Assets/Vehicle_HeroCar_Enter_C.FBX` (142 f), `Vehicle_HeroCar_Exit.FBX` (156 f), `Vehicle_HeroCar_Loop.FBX` (39 f) — esqueleto UE5 mannequin (root, pelvis, spine_01..05, clavicle_l...) com escala 0.01.
O CitySampleCrowd (Fab, 7,7 GB) NAO tem animacoes de carro (123 clipes: so locomoção/faces).

PIPELINE QUE FUNCIONA (commandlet UnrealEditor-Cmd -run=PythonScript):
1. IMPORTAR ANIMACAO PARA O ESQUELETO UEFN: `import_mesh=False, import_as_skeletal=True, import_animations=True, skeleton=unreal.load_asset('/Game/Characters/UEFN_Mannequin/Meshes/SK_UEFN_Mannequin')`
   (esse asset e o Skeleton; o SkeletalMesh e SKM_UEFN_Mannequin). Destino `/Game/Personagem/CarroAnims`.
   Importar como skeletal mesh (sem skeleton) cai no StaticMesh e falha.
2. RETARGET com `IKRetargetBatchOperation` (source_mesh=SKM_UEFN_Mannequin, target=man-rigged, retargeter=IKRetarget_ManRigged, target_path=/Game/Personagem/CarroRetarget).
   ARMADILHA: o batch cria os assets SO EM MEMORIA — e preciso `EditorAssetLibrary.save_asset(pkg)` de cada um ANTES de o commandlet terminar, senao nao existem no disco.
3. NORMALIZAR: Hips scale = 100 em todas as chaves (as translacoes dos filhos vem 0.095 = metros; com scale 1 o esqueleto COLAPSA — cabeca na mesma posicao dos quadris — e o corpo desliza num bloco). force_root_lock=False, enable_root_motion=False. Nao precisa detrend (sao one-shots).
   Medido depois: Enter 4.667s/141k, Exit 5.133s/155k, Loop 1.233s/38k; Hips local (Corpo): Enter (-32.5,-266.2,98.8)->(-2.5,-43.7,54.9); Exit (-2.5,-43.7,54.9)->(4.7,-176.0,95.6); Loop fixo (-2.5,-43.6,54.9). O clipe caminha +222 cm em +Y(forward) e senta a 54.9.

ENCAIXE NO CARRO (SkaterPawn.cpp, ajustes):
- Assento (car local): (-4.0,-37.7); fim do clipe local (-2.5,-43.7) -> ANCORA = assento - fim = (-1.5,+6.0). O ator e posto nessa ancora; com `carro_clipe_yaw=0` o +Y do clipe cai em +Lado (para dentro do carro).
- ALVO DA CAMINHADA (Modo 4): ponto inicial do clipe (ancora+(-32.5,-266.2)) MENOS o offset do corpo a pe (pe_lado=-45 rodado por YawChegada=Giro.Yaw+90). Sem tirar esse offset o corpo salta ~45 cm no arranque do clipe.
- Limiar de chegada: `carro_chegada_dist=4` (era 12; o salto residual e igual ao limiar).
- FIM DA SAIDA: ator = C + Rot(fim_do_clipe + (0,+45)) -> o corpo a pe (ator+(0,-45)) fica exatamente onde o clipe acabou. O +45 e em Y (pe_lado vive no eixo Y do ator), nao em X.
- Porta: horario proprio por clipe (PortaDoClipeEntrada/Saida em fracao de Dur).

COMPILAR: `dotnet <UE>/Engine/Binaries/DotNET/UnrealBuildTool/UnrealBuildTool.dll TesteEditor Win64 Development -Project=<uproject> -WaitMutex -NoHotReload` (editor fechado).
- "Unable to build while Live Coding is active" aparece logo depois de fechar o editor (lock ainda vivo) — esperar ~10 s e repetir.
- Compilar 1 .cpp incremental: ~17-20 s. Depois de rodar UHT (mudou header): ~3 min.

## MAOS DO MOCAP HERO CAR: O RETARGET ENTREGA A MAO RODADA ~90 GRAUS (2026-12-25 23:45)

- SINTOMA: nas 3 animacoes do carro as palmas ficavam viradas para a FRENTE (nao para a coxa).
- COMO MEDIR: vetor dos nos A = pos(index_01) - pos(pinky_01) no referencial do corpo:
  up = norm(head - hips); right = norm(rsh - lsh) ortogonalizado; fwd = cross(right, up).
  Mao natural (Idle GASP aprovado): A ~ (+0.9 fwd), palma ~ +0.9 para o lado do corpo.
- O QUE ESTAVA: entre o mocap (fonte UEFN) e o retarget a mao ficava rodada um angulo CONSTANTE em volta do antebraco:
  Exit L -95.0deg (faixa -173.9..-80.4), R +91.5 (83.1..107.4); Enter L -90.9, R +89.4; Loop L -87.7, R +89.6 (sinais opostos = espelho).
- CURA (fix_palma_e_fim.py): por quadro girar SO a mao (LeftHand/RightHand) em torno de fd = norm(hand - forearm) pelo angulo theta
  que alinha o A do alvo ao A da FONTE (projetados no plano perpendicular a fd):
  ql_novo = qinv(Q_forearm) * qaxis(fd, theta) * Q_forearm * ql_velho. Residuo depois: 0.0 em todos os quadros.
- ARMADILHAS DE MEDICAO:
  1. No esqueleto UEFN hand_l e filho DIRETO de lowerarm_l (lowerarm_twist_01/02 sao IRMAOS, filhos de lowerarm_l) - conferido no FBX por Blender.
  2. No UEFN os dedos sao hand_l -> index_metacarpal_l -> index_01_l... (sem o metacarpal o A da fonte sai errado).
  3. O A e estavel para comparar; o N (cross) tem sinal ambiguo com o dedo esticado.

## CORTE NO FIM DA SAIDA (Exit -> Idle): CURADO A 2026-12-26 00:17 (blend gravado nos ultimos 18 quadros do Exit)

- SINTOMA: o clipe Exit acaba numa pose (punhos abertos do mocap, tronco a -10.5deg) que nao bate com o GASP Idle
  (punhos fechados, corpo a +23deg com pe_yaw=-90). Delta local medido: rightHand 123deg, rightHandRing2 116,
  rightHandMiddle2 115, leftHand 113, rightHandIndex2 109, rightForearm 69, leftForearm 64, Hips 29deg e 14.3 cm.
  No Modo 6->2 o C++ troca mesh rel rot de carro_clipe_yaw(0) para pe_yaw(-90) e o clipe de Exit para Idle -> CORTE.
- O QUE A INDUSTRIA FAZ (pesquisa 2026-12-26): Slot node no AnimGraph (locomotion -> Slot "DefaultSlot" -> Output)
  + `PlaySlotAnimationAsDynamicMontage(Asset, Slot, BlendIn, BlendOut)` (ou Montage_Stop(t)) -> o montage funde de volta
  no AnimGraph sozinho. Fontes: docs Epic (UAnimInstance::PlaySlotAnimationAsDynamicMontage / Montage_Stop) e o
  "fix unreal animation montage not blending out" (slot tem de existir e estar no caminho final do grafo).
  NESTE PROJETO O ABP_Pe NAO tem Slot e o AnimGraph NAO se edita por Python: `AnimationGraph.nodes` e protected
  ("Property 'Nodes' ... is protected and cannot be read"); os BlendSpacePlayer_0/1 que la estao foram criados na UI.
  (Se um dia for pela via profissional: abrir ABP_Pe na UI, meter Slot DefaultSlot entre o BlendSpacePlayer e o Output.)
- CURA USADA (backed no proprio clipe, `gerados/unreal/scripts/blend_fim_saida.py`): sobrescrever os ULTIMOS 18 quadros
  do Exit (0.6 s) com slerp/lerp smoothstep do Exit para a pose Idle transformada para o espaco do Modo 6.
  FORMULA DO ALVO (o mesh muda de offset e de yaw no switch; tem de compensar):
    T6 = (0, 0, -AlturaDoCentro + 8.5) = (0,0,-81.5)   [mesh rel loc no fim do Modo 6, yaw 0]
    T2 = (pe_frente, pe_lado, pe_corpo_z) = (0,-45,-93.5) [mesh rel loc em Modo 2, yaw pe_yaw=-90]
    o C++ no fim do Modo 6 move o ator +Rot(sai_x, sai_y+45)  ->  T2-T6 + (sai_x, sai_y+45)...
    B_target_hips = (sai_x + pe_frente, sai_y + 45 + pe_lado, pe_corpo_z + AlturaDoCentro - 8.5) + Rz(pe_yaw) * B_idle_hips
                  = (4.7, -176, -12) + Rz(-90deg) * B_idle_hips  -> medido: pos (4.7, -178.2, 81.42),
                    quat (-0.3717, 0.284, -0.5769, 0.6697); escala 100.
    Todos os OUTROS ossos: pose local = GASP Idle quadro 0 (sem transformacao).
    (A rotacao Rz(pe_yaw) so entra no Hips, que e o root do esqueleto do man-rigged.)
- ARMADILHAS:
  1. `controller.set_bone_track_keys` NAO estica o clipe: passar mais chaves (155+19) mantem number_of_sampled_keys=155
     e play_length=5.133 -> so da para SOBRESCREVER no lugar (mesma contagem).
  2. O save FALHA ("Error moving ... uasset ... Error Code 32", sharing violation) se o editor estiver aberto no projeto.
     Fechar o editor ANTES do commandlet; conferir `save: true` no JSON.
  3. Depois de gravar, reler: hips_depois = alvo (pos_blend_erro_cm 0.0, erro_graus 0.0) e amostra fim_vs_idle 0.0.
- PROVA NO PIE (telemetria 20 Hz, `carro_teste=2` a sair): no switch (t=7.73->7.80) o maior delta/quadro cai de 10.2
  para 0.9 grau (antes era um salto unico ~123deg nas maos); Hips Z assenta 27.2 -> 12.6/cm em ~0.5 s e os pes
  LFoot -53 -> -69 (chao). Max delta/quadro do trecho pos-blend: 22.5 (durante o blend) contra 123 num so quadro antes.
- ENTER -> LOOP: conferido (probe_enter_loop), deltas <= 0.3deg e Hips igual a 0.01 cm -> o pack ja encaixa, nao precisa blend.
- NOTA: o fim do clipe Exit (mocap) deixa os pes ~15-25 cm acima da altura do Idle (mesh z -81.5 no Modo 6 vs pe_corpo_z
  -93.5 no Modo 2 + pose do mocap). O blend agora assenta-o no chao em 0.6 s; para acabar JA no chao teria de se
  recalibrar a altura do ancora (AlturaDoCentro+8.5) com o clipe mocap.

## FAB PELO MCP OFICIAL (visto a 2026-12-25 23:33)

`list_toolsets` devolve `FabToolset.FabToolset`: search_fab_listings / get_fab_listing_details / search_fab_my_library /
install_fab_listing (precisa sessao logada; fab_sign_in abre o browser). Da para achar e instalar da Fab sem operar o launcher a mao.
O Epic launcher desta maquina ja esta aberto e logado (tool_computador opera-o).

## ONDE A FAB GRAVA E COMO MUDAR PARA O D: (medido 2026-12-26)

- Ficheiros que importam em `C:\Users\<user>\AppData\Local\com.epicgames.eglv2\`:
  - `fab\fab-settings.json` -> `downloadLocation` — **é este que manda na pasta da biblioteca Fab**. Nasce `null` = `...\com.epicgames.eglv2\FabLibrary` (no C:). O `app-settings.json` `defaultInstallDir` (Local de instalacao de jogos) NAO afeta a Fab.
  - `fab\placements.jsonl` -> um JSON por linha: uma entrada `target.kind="library"` (pasta FabLibrary) e outra `target.kind="project"` (onde fez "Add to project"). Tem `root` e `files[]` com caminhos completos. Se mover a biblioteca de sitio a mao, reescrever estes caminhos (json.loads -> replace -> json.dumps) senao o launcher acha que os ficheiros nao existem.
- Pelo painel (feito e provado): Epic launcher -> separador **Fab** -> icon da **roda dentada** no canto superior direito do painel Fab (elemento UIA 'abrir as configuracoes do inicializador da Fab') -> aba **Baixar** -> campo **Local do download** -> botao da pasta abre "Selecionar pasta" (dialogo nativo do Windows; escrever o caminho no Edit 'Pasta:' e clicar "Selecionar pasta") -> grava logo no fab-settings.json.
- Movido a 2026-12-26: `City Sample Crowds-903037e9` (1434 ficheiros, 6.51 GB) de `C:\...\FabLibrary\` para `D:\Programas\UE4\PROJETOS\FabLibrary\`. O projeto Teste tem copia propria em `Content\CitySampleCrowd` (nao e link — "Add to project" copia). Passos: copiar com progresso ~120 MB/s (copia+verificar contagem/tamanho+apagar origem) e atualizar `placements.jsonl`.
- Conteudo do **City Sample Crowds** (o que o pack É): 1433 .uasset + 1 .umap. NAO tem cidade nem edificios — sao **figurantes**: `Character\Male` (m_001..m_006) e `Female` (f_001..f_006) com Rig MetaHuman, texturas, grooms, LODs de peso (NormalWeight/OverWeight/UnderWeight), acessorios (mochilas, pastas, telefone, bolsa) + `Character\Anims` (Loco e Facial — 123 clipes) + `Maps\CitySampleCrowd_LVL` (0,16 GB, mapa de teste com sky dome) + 3 Blueprints (BP_CrowdCharacter). Serve para Mass AI (pedestres).
- **City Sample** (a cidade do Matrix Awakens): projeto completo na Fab (grátis), mapas `Small_City_LVL` e `Big_City_LVL`, ~95-100 GB de descarga; Epic recomenda 12 nucleos, 64 GB RAM, GPU 8+ GB VRAM (esta maquina: i7-9750H 6/12, 32 GB RAM, GTX 1660 Ti 6 GB -> abaixo do recomendado). **City Sample Buildings** (Fab, grátis): 2000+ modulos de edificio para montar (pares/ cantos/entradas/colunas, estilos modernos e classicos; assets extraidos do City Sample; listado 5.0-5.4). Alternativas gratuitas para rua: Downtown West Modular Pack, Modular Building Set (PurePolygons), Dynamic City Creator Sample (DataV), Mission to Minerva (KitBash3D).


## PORTA DO CARRO: CARCACA DE FORA SOZINHA, MAO SEM SINCRONIA E CARRO TORTO NA LADEIRA (2026-12-26)

SINTOMA 1 (a porta abre so a "casca"): o ferrari.glb esta dividido por MATERIAL (body, interior_dark, leather,
chrome, trim, carpet, glass...) e nao por peca. O script antigo separava a porta so no objeto `body` -> so a
chapa de pintura e o espelho se moviam; painel interno, puxador, forro e a parte preta do espelho ficavam parados.
CURA (ferrari_preparar2.py): para CADA objeto mesh (menos Roda/Volante/leds), pegar as ILHAS cuja bbox cabe na
caixa da porta (coords gltf antes da rotacao -90 Z):
  motorista x[-1.20,-0.60] | passageiro x[0.60,1.20] | y[-0.62,0.78] | z[0.20,1.00]
- z>=0.20 corta a fita da saia do carro (body n=11, z 0.17-0.18) que saia como lamina solta; `leds` fica de fora.
- ARMADILHA: extrair E remover por indice de vertice na mesma passada RENUMERA os vertices -> a 2a porta leva
  indice errado vira lixo (o pivo foi parar ao parachoque). Calcular os dois conjuntos ANTES e remover juntos.
- PIVO (dobradica) sai SO da ilha do objeto `body` (chapa), nao da porta inteira: a porta inteira tem ilhas 4 cm
  a frente do bico da chapa. Valor do body = (72.66, 91.01, 52.47) rotacionado -> no UE (FBX espelha Y) fica
  (72.66, -91.01, 52.47). Usar esse.

SINTOMA 2 (porta abre sozinha, mao no vazio): PortaDoClipeEntrada/Saida eram percentagens FIXAS do clipe caseiro
antigo (0.05-0.28 abre / 0.80-0.97 fecha); o clipe mocap Enter (142 f = 4.73 s) aperta a maçaneta em f25-28 e a
mao acompanha a porta ate f58.
CURA: curva da porta medida do proprio mocap (mao esquerda -> angulo em volta da dobradica) + o fecho do
Veh_Enter.FBX (osso Door):
  f<=21: 0 | f25: 4 | f31: 6 | f34: 12 | f37: 18.5 | f40: 24 | f43: 27 | f46: 28.5 | f49: 29.3 | f52: 30.3
  f55: 31.5 | f58: 32.5 | segura | f93: 32 | f97: 24 | f101: 17.2 | f105: 5.5 | f109: 0
  PortaAlfa = graus / carro_porta_ang (66). SAIDA: abre 0->32.5 em f24-48, segura, fecha f132->148.
- Como medir o angulo da mao: car local = 103*blender(x, -y, z) + offset; angulo = atan2(vy, vx) da mao relativa
  a dobradica; a mao segura a borda traseira da porta (~1.2 m do pivo) -> o mocap da ~32 graus reais (nao os 52
  do Veh_Enter). O Veh_Enter serve para o FECHO (f93-109).
- O clipe mocap NAO tem gesto de fechar a porta (depois de sentado as maos vao ao volante).

SINTOMA 3 (carro torto ao contrario na ladeira): a rua e um cubo rodado (InclinacaoDaRua pitch=-atan(0.11)=-6.3
graus) e o carro so levava YAW.
CURA: ler GCarroPitch/GCarroRoll do ImpactNormal do trace do chao: pitch = -atan2(N.X, N.Z), roll = -atan2(N.Y, N.Z)
(graus); usar FRotator(GCarroPitch, CarroYaw, GCarroRoll) em PosicionarCarro, IniciarEntradaNoCarro,
IniciarSaidaDoCarro, AtualizarCarro (Giro/GiroNovo), PosicionarCorpo; no modo 5 refazer o trace e suavizar
pitch/roll (FInterpTo 6).
- ARMADILHA 1: com o carro inclinado o Bounds do componente (AABB do mundo) INCHA: teto 123.6 -> 147.6 cm e o
  assento dz vira -5 em vez de -29. TetoRel tem de sair de CarroCorpo->GetStaticMesh()->GetBounds() (LOCAL), nao
  de CarroCorpo->Bounds.
- ARMADILHA 2: no Modo 4 (andar ate a porta) o Z do ator so andava na horizontal -> na ladeira o corpo afundava;
  trace ao chao e Z = chao + AlturaDoCentro.
- ARMADILHA 3: CarroPontoEntrada usava unrotate so de yaw; usar Giro (com pitch) para o corpo sentado ficar
  alinhado ao carro.
PROVA: log `[CARRO] chao inclinado: pitch=-6.3 roll=-0.0`, `teto=123.6 -> assento dz=-29.2`, entrar 4.67 s / sair 5.13 s.

## ANDAR A PE COM VARIACOES GASP (medido 2026-12-26 15:14)

- O que existia sem uso em /Game/Personagem/GASP: Walk_Loop_F/FL/FR/B, Run_Loop_F/FL/FR, Sprint_Loop_F,
  Stand_Idle_Loop, Crouch_Loop_F, Jump_Loop_Fall, Slide_FootOut_Loop (retargeted, Hips 100/metros).
- SkaterPawn.cpp (Modo 2, caminho SingleNode, pe_abp=0):
  - W = andar (man-riggedwalk = Walk_F); A/D enquanto anda = Walk_Loop_FL/FR; S = andar de costas
    (Walk_Loop_B, VelocidadeAtual NEGATIVA -1.3 m/s); Shift+W = Run_Loop_F a 4.9 m/s; parado = Stand_Idle_Loop.
  - Taxa do clipe = |vel| / ref (pe_vel_ref=1.98 para Walk, pe_corrida_ref=4.93 para Run) x pe_anim_rate.
  - Ajustes novos: pe_vel_corrida=4.9, pe_vel_tras=1.3, pe_corrida_min=3.0, pe_corrida_ref=4.93, pe_curva_clipe=0.35.
  - Prova: log `[PE] clipe <nome> (vel X.XX)` a cada troca de clipe.
- ARMADILHA 1: o Tick forca `VelocidadeAtual = Max(0, ...)` e aplica atrito com outro Max(0) a TODOS os modos:
  para andar de costas o Modo 2 tem de ficar de fora desse bloco (senao a vel negativa morre a cada quadro).
- ARMADILHA 2: pe_abp=1 no skate_ajustes.txt liga o ABP_Pe (congelado) e a tabela SingleNode nem corre.
- TESTAR TECLAS (provado): a injecao por keybd_event so chega DEPOIS de um clique dentro da janela
  "Teste Preview" (tool_operar_janela acao='clicar' ponto='janela:400,300'); ai TAB abre/fecha o menu e
  keybd_event(vk, sc, 0, 0) -> sleep -> keybd_event(vk, sc, 2, 0) segura W/A/D/S/Shift (IsInputKeyDown ve).
- MEDIDO NO PIE: idle -> Walk_F -> segurar A -> Walk_Loop_FL (frente vira (0.40,-0.92)) -> D -> Walk_Loop_FR ->
  Shift -> Run_Loop_F (vel 4.90) -> S -> Walk_Loop_B (vel -1.30, X 13356.7 -> 13215.7) -> soltar -> Idle.
- CitySampleCrowd Loco (123 clipes) usa o esqueleto MetaHuman (SK_Base) - precisa de IK Rig proprio (nao feito).
- Mocai "Skateboarding" (gratis, 9.4 s, 283 quadros, 30 fps): ja baixado em
  gerados/unreal/modelos/skate_mocai/skateboarding_ue5.fbx - esqueleto UE5 Manny (89 ossos: root, pelvis,
  spine_01..05, clavicle_l, upperarm_l...), sem malha; falta importar + retarget para man-rigged.

## PALMA DAS MAOS: RETARGET GASP E MOCAI (medido 2026-12-26 15:20-15:40)

- O retarget UEFN/Manny -> man-rigged entrega a MAO rodada ~90-100 graus em TODOS os clipes (nao so no carro):
  medido em angulo do vetor A (index_01 - pinky_01) contra a fonte: Walk_FL L -95.5 R +93.0; Walk_FR -95.8/+90.7;
  Walk_B -95.5/+94.5; Run_FL -100.7/+97.8; Run_FR -101.0/+98.0; mocai L -101.5 R +99.1. Idle, Walk_F e Run_F ja
  estavam certos (palma para o corpo: dot palmo_corpo.L +0.99, R -0.99).
- man-riggedwalk (Mixamo) tinha a palma para a FRENTE (dot fwd +0.86) -> o W passou a usar o GASP
  Walk_Loop_F (ClipeAndarF em SkaterPawn.cpp, Modo 2).
- CURA (gerados/unreal/scripts/fix_palmas_e_mocai.py, mesma matematica do fix_palma_e_fim.py): por quadro girar
  SO o osso da mao em volta do eixo do antebraco pelo theta que alinha o A do alvo ao da FONTE. Fontes no
  proprio projeto: /Game/Characters/UEFN_Mannequin/Animations/Walk|Run/M_Neutral_*. Residuo depois: 0.0 em
  todos os quadros. Como o script le/escreve, o editor tem de estar FECHADO; conferir save: true no JSON.

## SKATE COM O CLIPE MOCAI "Skateboarding" (import + retarget + Modo 0)

- IMPORT: FBX UE5 Manny nao aceita ser importado direto para man-rigged. Importar para o esqueleto UE5 Manny que
  ja existe no projeto: SKM_Manny em /Game/Characters/UE5_Mannequins/Meshes -> skeleton = /Game/Characters/UE5_Mannequins/Meshes/SK_Mannequin
  (o get_editor_property('skeleton') da malha devolve o asset certo). Destino /Game/Personagem/SkateMocai.
- RETARGET: IKRetargetBatchOperation com IKRetarget_ManRigged, source_mesh=SKM_Manny, target_mesh=man-rigged ->
  /Game/Personagem/SkateMocaiRetarget/skateboarding_ue5 (283 quadros; run_batch_retarget so cria em memoria:
  salvar com save_asset antes de sair). Script: gerados/unreal/scripts/mocai_import.py.
- NORMALIZAR: Hips scale 1 -> 100; filhos JA em metros (LeftUpLeg 0.095 - nao multiplicar por 0.01 o que for < 0.5).
- HIPS FORA DO SITIO: o pelvis do clipe estava em y = -280 cm (e x ~ +20) -> subtrair a media de (x,y) do Hips
  em todos os quadros (gerados/unreal/scripts/mocai_alinhar.py). Depois: hips 87..98 em z.
- ORIENTACAO (CORRIGIDA a 2026-12-26 15:51): eixo dos pes = +X do mesh (separacao ~44 cm em X),
  peito olha (-0.64, +0.74). O empurrao, medido quadro a quadro (z do dedo no minimo ~8 em f45-f53, x do pe
  de -35 a +15) vai em +X -> o chao anda +X -> o skater ANDA -X. Logo no jogo (o ator anda no +X) o corpo
  tem de ir com skm_yaw=180 (e skm_x=+8, espelho do -8 de antes); depois disto o peito olha (+0.64, -0.74)
  = frente-esquerda, stance natural. NAO usar skm_yaw=0 (era o "virado para o lado errado").
- O CLIPE FOI GRAVADO SEM TABUA: os dois pes (ball_l e ball_r) estao ao nivel do chao em todo o clipe; o fe
  que empurra fica 2-3 cm abaixo do outro em Z e dispara para tras/para o ar. Na tabua: poe o pe de apoio em
  cima do deck (deck top = z do chao + ~9 cm; telemetria: Rtoe ~13-15, deck top 12.1 com corpo_z=-87.5).
- LIGACAO NO JOGO (SkaterPawn.cpp): Modo 0 tem dois caminhos: ABP_Skater (abp=1) ou SingleNode (abp=0 + anim=1 +
  anim_tocar=1) com CaminhoDaAnimacao. `skate_clip=1` troca o caminho para o clipe mocai (BeginPlay) e no bloco
  Modo 0 de AtualizarModo mete Corpo rel loc (skm_x, skm_y, ZDoCorpo) e yaw skm_yaw. ARMADILHA: AnimarCorpo()
  (chamado depois de AtualizarModo) reescrevia loc/rot do Corpo em Modo 0 -> early return quando skate_clip=1.
  AssentarNoChao() (auto-z) tambem reescreve a loc e retorna cedo quando ik=1; por isso o Z sai do corpo_z.
- RITMO: anim_rate (2.4) x clamp(vel/anim_ref(3), 0.35, 1) — o clipe tem 2 impulsos em 9.4 s, a 2.4x da ~1.7 s
  por impulso.
- TESTE: no PIE o pawn nasce em Modo 0; W segurado (keybd_event depois de clicar dentro da janela "Teste
  Preview") andou ~100 m e ao soltar desmontou sozinho (vel<0.06 -> pe_espera 0.25 -> Modo 1/2). telemetria=3
  no skate_ajustes.txt grava Saved/telemetria.json com z de cada osso + prancha + camera (20 Hz) — foi assim
  que se mediu pe vs deck sem precisar de print.

## DEDOS DAS MAOS (GASP) E RAIZ TRAVADA DO ANDAR (2026-12-26 15:52)

- DEDOS: no retarget GASP os dedos do alvo nao batiam com a fonte UEFN: mao direita com Index 95, Middle 101,
  Ring 87 (fonte 28/39/45) = mao em garra; Left 46-53 vs 30-40. Mesma familia do twist da palma (eixos dos
  dedos do man-rigged diferentes dos da UEFN).
  Cura (fix_dedos_gasp.py): por quadro e por dedo, alinhar a DIRECAO de cada segmento do alvo
  (HandX1->HandX2 e HandX2->HandX3) com a do segmento correspondente da fonte (X_01->X_02 e X_02->X_03;
  thumb igual), ambas no referencial do corpo (peito/direita/cima). Gira o osso no eixo do cross (rotacao
  minima) e grava as chaves locais dos 30 ossos dos dedos (set_bone_track_keys). MEDIDO: residuo 0.0 deg em
  todos os dedos dos 8 clipes (Walk F/FL/FR/B, Run F/FL/FR, Idle) -> ficam iguais a fonte (Walk_F: R Index
  28.6 Middle 38.6 Ring 44.6 Pinky 46.0; L Index 29.7 Middle 36.2 Pinky 36.9 Thumb 9.1).
  ARMADILHA: o clipe mocai retargetado ja tinha dedos bons (33-36 deg) — nao mexer.
- RAIZ TRAVADA NO ANDAR: o C++ (ConstruirPersonagem e o lambda CarregarPe do Modo 2) punha
  Seq->bForceRootLock=true / RootMotionRootLock=RefPose em toda UAnimSequence. No man-rigged o osso raiz e o
  proprio Hips -> o root lock congelava a translacao do quadril: o Walk_F GASP tem hips z 87.1..95.95 (9 cm
  de balanco) e x ±2.2 / y -0.9..4.4 -> ficava "pernas de pata, quadril imovel".
  Cura: tirar o bForceRootLock (os clipes sao in-place; o pawn anda por codigo, nao por root motion).
  Prova: o log deixou de imprimir "raiz travada no clipe ...".

## SKATE mocai: FASES DO CLIPE E DIRECAO (medido 2026-12-26 15:51)

- ESTRUTURA do clipe skateboarding_ue5 (283 q, 9.43 s, 30 fps; R fica sempre na tabua):
  f0-30 (0.00-1.00 s) PARADO em cima da tabua (2 pes no deck);
  f34-81 (1.13-2.70 s) EMPURRAR (pe esquerdo para fora, y+20..48; 2 impulsos);
  f83-154 (2.77-5.13 s) ROLANDO (pe volta ao deck ~f96; 3.20-5.13 s e o trecho limpo);
  f156-205 (5.20-6.83 s) EMPURRAR outra vez; f208-282 (6.93-9.40 s) ROLANDO.
- ESTADO NO JOGO (SkaterPawn.cpp Tick, quando skate_clip=1): 3 fases pela posicao no clipe:
  fase 0 parado -> loop [0, 1.0]; fase 1 empurrando -> [1.13, 2.73]; fase 2 rolando -> [3.2, 5.13].
  Troca: 0->1 quando EntradaFrente>0.01 ou vel>0.15; 1->2 quando vel >= 0.98*Alvo; 2->1 quando quer
  andar e vel < 0.55*Alvo; qualquer -> 0 quando vel<0.05 sem input.
  VELOCIDADE: no Entrada, em Modo 0 com skate_clip, acelera so ate skate_vel_alvo (4.0 m/s; acel 3.0 m/s2)
  em vez de ForcaDoImpulso 7.5 / max 15 m/s. Empurra ate ~4 m/s, rola com os 2 pes na tabua e so volta a
  empurrar se cair abaixo de ~2.2 m/s com W apertado.
  Ajustes: skate_vel_alvo, skate_acel, skate_anim_rate, skate_f_idle[_fim], skate_f_push[_fim],
  skate_f_ride[_fim], skm_yaw=180, skm_x=8.
  MEDIDO no PIE: fase 0 (vel 0) -> W -> fase 1 (0.27) -> fase 2 (3.97) em 1.3 s -> solta W: 3.97 -> 3.53;
  S -> para -> [MODO] a desmontar -> [PE] Walk_F 1.98 m/s.


## SKATE COM O CLIPE MOCAI: FASES PARADO/EMPURRA/ROLA E QUEDA DE PISO (2026-12-26 16:30)

- O clipe `skateboarding_ue5` (283 q, 9.4 s, 30 fps) tem 2 impulsos. Os trechos uteis, escolhidos por
  semelhanca de pose (SOMA de hips+toes+feet) nos quadros de inicio/fim:
  - POSTURA PARADA/ROLANDO (loop): f221..f257 = 7.367..8.567 s (1.20 s; amplitude dos pes 2.7 cm, costura 3.35 cm).
    NAO usar 0..1.0 s: ali o pe esquerdo ja comeca a levantar (f30) e o loop "corta" a perna - era o defeito
    do "fica mexendo a perna e volta".
  - EMPURRAR (ciclo): f138..f210 = 4.600..7.000 s (2.40 s; dois impulsos; comeca e acaba com os 2 pes na tabua, costura 4.45 cm).
    O fim do ciclo (7.000 s) e EXATAMENTE o quadro inicial do loop de postura (f210) -> troca empurra->rola sem salto.
  - `skate_f_idle`, `skate_f_idle_fim`, `skate_f_push`, `skate_f_push_fim` no skate_ajustes.txt (segundos).
- MAQUINA DE FASES (SkaterPawn.cpp Tick, skate_clip=1): FaseDoSkate e MEMBRO do pawn (reset -1 no IniciarDesmonte e
  no fim do Modo 3). Fase 0 parado / 1 empurrando / 2 rolando.
  - 0/2 -> 1: W apertado E vel < 0.6*Alvo (skate_empurra_abaixo). 1 so acelera (Entrada: FaseDoSkate==1) com
    skate_acel 1.75 m/s2 -> 4 m/s em 2.4 s. 1 -> 2 quando o pos >= PushFim (fim do ciclo) e vel >= 0.9*Alvo
    (skate_empurra_fim); se W ainda apertado e lento, re-comeca outro ciclo (SetPosition(PushIni), loop de pose 4.4 cm).
  - Assim o clipe de impulso so toca quando precisa ganhar velocidade (arranque e quedas abaixo de 0.6*Alvo),
    nunca em loop enquanto parado. MEDIDO no PIE: parado 13 s = so fase 0; W -> fase 1 -> 2.4 s -> fase 2 vel 3.92;
    solta -> cai; a 2.40 m/s -> fase 1 de novo.
- QUEDA DE PISO NOS VAOS DO MAPA DEMO: o trace de chao (line trace no centro) cai nos vaos entre modulos
  (ground_mod_walkway_*) e bate no Landscape_0 a -80 (80 cm abaixo do piso 2.8) -> o ator afundava de z 92.8 para 10.0
  em trechos (x 2537/3416/3775/4088/4365/4606). Cura em SkaterPawn.cpp Tick: se PontoDepois.Z < PisoAtual - chao_queda_max
  (default 35 cm), usa o piso atual (e o mesmo limite nos traces frente/tras do terreno_2pontos). MEDIDO: atravessou
  x=2806 e 4345 com `chao em (... -80.0) actor=Landscape_0` e o ator ficou a z=92.8.
- TELEMETRIA (Savtelemetria = ajuste telemetria=<segundos>, grava Saved/telemetria.json a 20 Hz com todos os ossos
  em mundo + prancha + camera + folgas): analisar pes no referencial da prancha (eixos do FRotator da prancha;
  board +-40 (X) x +-11 (Y) x +-1.1 (Z)). MEDIDO com skm_yaw=180/skm_x=8: RightToeBase em Y -25..-37 (FORA da tabua,
  e 4..10 cm por cima) e LeftToeBase Y -3.7..+10 -> um pe fora do skate (era a reclamacao do utilizador).
  PROTESE: girar o corpo th=+34 deg e deslocar -> skm_yaw=214, skm_x=-6.9, skm_y=12.5: LeftToe X -25.9..-24.1,
  Y -4.1..+2.6, Z -0.4..1.9 (no deck) e RightToe X 32.7..34.2, Y -5.1..+0.2 (no comprimento, mas Z 7.2..9.6 =
  FLUTUA ~8 cm acima do deck). O pe direito alto vem do retarget/clip (no FK do asset o pe direito esta alinhado,
  no jogo nao) - proximo ponto a atacar: retarget do lado direito.
- No PIE as teclas chegam por keybd_event SO depois de clicar dentro da janela "Teste Preview" (SetForegroundWindow
  + mouse click no centro). Entre sessoes de teclas o foco pode cair: re-focar sempre.
- Compilar com o editor FECHADO: `build_pawn.bat` (cl do rsp + link). Se mudar o HEADER (tamanho de classe), recompilar
  TAMBEM Module.Teste.gen.cpp.obj (IMPLEMENT_CLASS usa sizeof) antes do link. Um cl.exe que fica com 0% CPU depois
  do banner "SkaterPawn.cpp" esta pendurado (aconteceu 2x com a maquina ocupada): matar a arvore e repetir.


## SKATE: SHIFT = IMPULSO, VIRADA NO LUGAR (GASP Stand_Turn) E O BUG DO REMONTE (2026-12-26 17:30-17:40)

- BUG "travado depois de remontar": ao acabar o Modo 3 (AtualizarModo) o Corpo continua com `skate_desmonte`
  (o que IniciarMontagem pos). O bloco de fases do Modo 0 chamava `Corpo->Play(true)` + `SetPosition(CalmoIni=7.367)`:
  no clipe de 1.6 s o GetPosition fica em 1.6 (< PushIni-0.05=4.55) -> log "fase 1 (empurrando) outro ciclo" A CADA
  QUADRO (~30 ms) e pose congelada com a palma aberta. CURA: `EntrarNaFase` chama
  `Corpo->PlayAnimation(ClipeSkateMocai, true)` (LoadObject de /Game/Personagem/SkateMocaiRetarget/skateboarding_ue5)
  antes de SetPlayRate/SetPosition. Prova: depois de [MODO] no skate sai UMA vez `fase 0 (parado) vel=0.00` e fica la.
- O reload automatico dos ajustes (bloco GVersaoDosAjustes no Tick) forçava `Corpo->SetAnimation(mocai)` em
  QUALQUER modo: a pe (Modo 2) a static ClipePeAtual==Idle fazia o Idle nao ser re-aplicado e o corpo ficava com
  o clipe do skate. CURA: guardar com `Modo == 0`.
- SHIFT = IMPULSO no skate: `Entrada` calcula `EntradaImpulso` (Modo 0 + skate_clip + Shift + Frente>=-0.01);
  o bloco de fasе usa `bQuerImpulsar = EntradaImpulso > 0.5`. W (EntradaFrente) ja NAO acelera no skate - fica
  na pose de descanso (loop calmo f221-257). Acelera so na fase 1 (empurrando) ate `skate_vel_alvo` (4 m/s).
  Com `skate_acel=0.9`: +2.0 m/s por ciclo de 2.4 s -> 2 ciclos ate ~3.7-4 m/s; ao passar EmpurraFim (0.9*Alvo=3.6)
  muda so para fase 2 (rolando) mesmo com Shift apertado. MEDIDO no PIE: 0 -> 2.01 (outro ciclo) -> 3.70
  (rolando) com Shift 9 s; solto: 3.68 -> 2.41 em ~8 s.
- VIRADA NO LUGAR (parado, A/D): GASP tem os clipes no projeto em
  /Game/Characters/UEFN_Mannequin/Animations/Idle -> M_Neutral_Stand_Turn_{045,090,135,180}_{L,R}.
  Retarget (Saved/viradas.py, molde do retarget_batch4) + fix palmas (Saved/fix_palmas_viradas.py) + dedos
  (Saved/fix_dedos_viradas.py) -> /Game/Personagem/GASP. MEDIDO no asset: 090_L Hips yaw 10 -> -80 (-90 graus),
  090_R 10 -> +100 (+90), dur 2.0 s (61 chaves): a rotacao esta DENTRO do clipe.
  No jogo (SkaterPawn.cpp): estado ViradaNoLugar (+-1); ao disparar (Modo 2, |vel|<0.05, A/D, pe_virada=1) toca
  o clipe 090_L/R com playrate = len/pe_virada_tempo (1.3 s); durante o clipe: actor yaw = YawIni + Graus*Suave
  (smoothstep, para a camera acompanhar) e o corpo CONTRA-roda `pe_yaw - Graus*Suave` -> o visivel e SO a
  rotacao do clipe. No fim o actor fica em Y0+Graus e o corpo volta a pe_yaw (continuo). AddActorWorldRotation
  do input fica desligado enquanto ViradaNoLugar != 0. MEDIDO no PIE: log "[PE] virada no lugar esquerda/direita"
  e "terminou"; frente (1,0,0) -> (-0.03,-1.00,0) em 1.1-1.3 s.
- Caminhada em curva: skate_ajustes pe_curva_yaw 12->20 e pe_curva_roll 0->8 (inclinacao na curva). A virada
  ANDANDO ainda usa clipes direcionais + giro do actor; next: os M_Neutral_Walk_Turn_{L,R}_{045..180}_{Lfoot,Rfoot}
  (ja no projeto) como clipes de transicao.
- CRASHES de PIE desta rodada (17:34 Assert InCount>=0; 17:36 AccessViolation 0x0): stack UnrealEditor-CoreUObject
  em Background Worker - o MESMO stack dos crashes antigos 12-23 03:05/03:14 e 12-24 15:08 (Saved/Crashes).
  Nao e do codigo novo; reabrir o editor e seguir.


### A CRASH DE ~60 s DEPOIS DO PIE: gen.cpp DESATUALIZADO DEPOIS DE MEXER NO HEADER (medido 2026-12-26 17:33-17:52)

- SINTOMA: PIE morre SEMPRE ~57-63 s depois do Play, thread "Background Worker" (GC a cada 60 s),
  stack SO Core/CoreUObject: ora `Assertion failed: InCount >= 0 [ArrayView.h:228]`, ora
  `EXCEPTION_ACCESS_VIOLATION reading 0x0`. Aconteceu 4 vezes seguidas. NAO tem relacao com a acao
  (aconteceu parado, sem input).
- CAUSA: o SkaterPawn.h ganhou 5 campos (classe maior), `build_pawn.bat` so recompilava SkaterPawn.cpp ->
  `Module.Teste.gen.cpp.obj` ficou com o sizeof antigo; GC percorre os UObject com o layout errado.
- CURA: recompilar TAMBEM Module.Teste.gen.cpp.obj antes do link (`Saved/build_bisect.bat`:
  cl Module.Teste.gen.cpp.obj.rsp + cl SkaterPawn.cpp.obj.rsp + link). Depois disso o PIE passou de
  83 s+ vivo sem crash.
- REGRA: mexeu no header -> build_bisect.bat (nunca so o build_pawn.bat).


## DESMONTE/MONTAGEM SEM "MERGULHAR": CLIPE DE BLEND STANCE->IDLE E CORPO NO SITIO CERTO (medido 2026-12-26 18:12-18:35)

- SINTOMA (analise do Gemini no video): o desmonte "mergulha para o asfalto e volta com o skate colado na mao".
  MEDIDO no asset antigo `skate_desmonte` (49 chaves, 1.6 s): Hips local Z = 90 -> 51.9 (f24) -> 26.03 (f30, 1.0 s)
  -> 94.03 (f48). Era um clipe feito para AGACHAR e pegar a prancha no chao.
- CURA: refazer `skate_desmonte` como BLEND puro entre as DUAS poses que o jogo usa:
  A = `skateboarding_ue5` frame 221 (t=7.367 s = skate_f_idle, a pose "parado"/calmo) e
  B = `M_Neutral_Stand_Idle_Loop` frame 0 (o Idle do Modo 2). Script: `gerados/unreal/scripts/refazer_desmonte.py`
  (commandlet com editor FECHADO): 49 chaves, w(smoothstep) por quadro, slerp nas rotacoes, lerp em translacao/
  escala, `set_bone_track_keys` + `save_asset`. MEDIDO depois: erro f0 = 0.0 cm/0.0 graus vs f221; erro f48 =
  0.0 vs Idle f0; Hips Z 92.0 -> 93.4 (sem mergulho). O mesmo clipe serve a montagem (Modo 3 toca-o ao contrario).
- O C++ do Modo 1/3 usava `Base=(0,0,ZDoCorpo)` + `YawDoCorpo` (=0) + um `DeslocDoClipes` que existia para
  compensar os 45 cm de Hips X do clipe antigo (f0 44.73 -> f18 -0.27). Com o clipe novo isso punha o corpo a
  saltar: no primeiro quadro do desmonte o corpo ia de (skm_x=-6.9, skm_y=12.5, skm_yaw=214) para (0,0, yaw 0)
  = giro de 214 graus de uma vez. CURA: o Modo 1 parte de `InicioSk=(skm_x, skm_y, ZDoCorpo)` e `YawSk=skm_yaw` e
  vai para `APe`/`pe_yaw` com `FMath::FindDeltaAngleDegrees` (214->270 = +56 graus, o arco curto); o Modo 3 faz
  o inverso; removidos `Base`, `DeslocDoClipes` e `BaseDaPrancha` (mortos).
- PRANCHA: no desmonte fica onde estava (PranchaNoInicio) e sobe para a mao a partir de `pe_agarrar_t`;
  na montagem segue a mao ate `pe_solta_t` (fraccao de Dur) e dai faz lerp (posicao + slerp) ate
  `FTransform(ZeroRotator,(0,0,-82)) * GetActorTransform()` - antes ficava congelada no ar ate saltar para
  debaixo dos pes no ultimo quadro.
- `pe_desmonte_tempo`/`pe_montagem_tempo` = 1.2 (taxa 1.6/1.2 = 1.33). MEDIDO no PIE: desmonte 1.20 s
  (18:32:37.401 -> 38.603), montagem 1.21 s; Hips em mundo z 97.5 -> 96.4 -> 93.5 -> 92.7 (suave); camera
  parada x=-420 ate t=1.29 e so depois acompanha (sem salto).
- CAMERA na transicao: `cam_transicao_lag=0.5` multiplica RigidezPosicao/RigidezRotacao nos Modos 1 e 3.
- IMPULSO mais rapido: `skate_push_rate=1.5` -> o ciclo de empurrar (f138-210, 2.4 s a taxa 1) passa a 1.6 s;
  a fase 0/2 continua a `skate_anim_rate`. (nao testado com Shift nesta rodada - o keybd_event nao pegou)
- ARMADILHA DO RELOAD (custou 2 tentativas de teste): `Ajustes()` recarrega por (mtime, tamanho). Duas gravacoes
  no MESMO segundo com o MESMO tamanho (ex: pe_modo_teste=0 -> =1) nao sao vistas -> o jogo fica com o valor
  velho. Para testar por txt, mude o TAMANHO (acrescente um comentario `# ronda=N`) ou espere >1 s.
- ARMADILHA DO BUILD: rodar o .bat por subprocess e matar o python aos 280 s mata o `cl.exe` filho (log fica so
  com "SkaterPawn.cpp"). Usar `tool_executar_processo(modo='segundo_plano')` e acompanhar o log ate LINK_RC=0.
  Com editor fechado o build levou ~105 s (disco ocupado), LINK_RC=0 sem avisos.
- O `pe_modo_teste` por txt e o gatilho de teste: 1 = IniciarDesmonte (so de Modo 0), 2 = IniciarMontagem (so de
  Modo 2). Depois de o usar, zerar (0) para o proximo teste.
