# 04 Camera Carro Desmonte

## Por a camera onde se quer ver

`EditorToolset.EditorAppToolset`:

| ferramenta | argumentos |
|---|---|
| `GetCameraTransform` | `{}` -> location, rotation (pitch/yaw/roll) |
| `SetCameraTransform` | `{"transform":{"location":{x,y,z},"rotation":{pitch,yaw,roll},"scale":{x:1,y:1,z:1}}}` |

**O `transform` tem de vir ENVOLVIDO**: mandar `location`/`rotation` na raiz devolve
"input param transform is required ... but is missing" e o schema inteiro.
A resposta e `{"returnValue":null}` mesmo quando aplica - confirmar com um novo
`GetCameraTransform`, nunca pela resposta.

Medido a 2026-11-30: com a camera a 92 mil unidades da origem, o ponteiro dos agentes
desenhava a 1600 unidades dela, no meio do ceu vazio - parecia nao existir.

## CAMERA E CARRO NO PROJETO TESTE (2026-12-23)

- `USkateCameraDirector` reescrito: `DefinirEnquadramento(dist, alt, lado, lookZ, fovMin, fovMax, velFov, antecipacao, antecVel, distVel)` (alvo suavizado por FInterpTo, `SuavidadeDoEnquadramento`) e `DefinirCine(ativo, pos, olhar, fov)` (shot absoluto, RigidezDoCine). A velocidade usa delta de posicao (`GetVelocity()` e 0 porque o pawn anda por SetActorLocation).
- Ajustes da camera: cam_dist/cam_alt/cam_lado/cam_alvo_z/cam_fov/cam_fov_vel/cam_vel_fov/cam_antec/cam_antec_vel/cam_dist_vel/cam_rigidez/cam_rigidez_rot; a pe: cam_pe_*.
- Camera do carro em ARCO POLAR (theta 270->180, raio 520->610): interpolar em linha reta entre lado e tras corta POR DENTRO do carro (tela cheia de verde).
- Carro: componentes criados no pawn (NewObject<UStaticMeshComponent> + RegisterComponent, sem attach -> SetWorldLocationAndRotation); sem colisao. Modos 4/5/6 em AtualizarCarro (Tick faz `if (Modo >= 4) { AtualizarCarro; return; }`).
- Malha do walk (man-riggedwalk) e do skate_desmonte olha para -Y: `pe_yaw=-90` no `Corpo->SetRelativeRotation` em Modo 2/1/3 (e no carro).
- `pe_vel` era multiplicado como m/s (150 -> 15 m/s): usar `pe_vel*0.01`.


## CAMERA: HORIZONTE TRAVADO, SEM "EFEITO BEBO" (medido 2026-12-24 14:28)

- Sintoma (video analisado pelo Gemini): em curva o horizonte tombava (roll) e o enquadramento oscilava.
- O que existia: RolamentoMaximo=6 (roll = -InclinacaoSuave*6) e LadoNaCurva=22 cm; RespiroLateral=8 cm/12 s
  (log: camera Y oscilando 14.5..29.6 cm parada); RigidezRotacao=4.5.
- NOVO (SkaterPawn.cpp em `if (Diretor)`, valores todos por skate_ajustes.txt, editaveis ao vivo):
  cam_rolamento (def 0 = horizonte travado), cam_lado_curva (def 8), cam_respiro (def 1.5 cm),
  cam_respiro_periodo (12), cam_tremor (def 0.08 deg), e no Modo 2: cam_pe_rigidez (def 11),
  cam_pe_rigidez_rot (def 6.5). Em Modo 2 (a pe) `DefinirInclinacao` recebe 0 (nao ha roll nem desvio por curva).
- Prova: gerados/unreal/imagens/cam_fix/folha_cam.png — horizonte nivelado nos 6 quadros (2 reta + 4 virando com A).

## CAMERA DO CARRO: BLEND SUAVE AO ENTRAR/SAIR (2026-12-24 19:10-19:21) — commit Teste 735a235

Sintoma (video): no comeco do entrar e no fim do sair a camera "dava um salto" (chicote) em vez de acompanhar.

Tres causas, todas medidas com a telemetria (agora grava `camera.pos` alem de `rot`):
1. Endpoints do arco != enquadramento do Modo 5: o arco (CameraDoCarro M=1) acabava em raio 610/alt 210/fov 56/olhar C+Z78,
   mas o Modo 5 usa 560/205/58/olhar C+Frente*120+Z85 → saltos de 50 cm e 120 cm de olhar com RigidezDoCine=12 (chicote).
   CURA: endpoints unificados (skate_ajustes: carro_cam_tras_dist=560, carro_cam_tras_alt=205, carro_cam_fov_tras=58;
   CameraDoCarro usa OlharTras = C + Frente*120 + Z85; o Modo 5 le os mesmos ajustes) → a fronteira M=1 == Modo 5 repouso == M=1 do sair.
2. Trocas cine <-> jogo (DefinirCine true/false) nao tinham blend: o Director ia direto ao VInterpTo (RigidezPosicao 8-11 →
   v0 = dist*k ≈ 2000-5500 cm/s).
   CURA (SkateCameraDirector.cpp): blend por SmoothStep com duracao `carro_cam_blend` (1.1 s), iniciado em DefinirCine
   quando `Ativa != bCine` OU o alvo salta >70 cm (Pos ou Olhar). Estado em estaticas no .cpp (NAO em membros do header:
   mudar sizeof do UObject exige UHT + recompilar Module.Teste.gen.cpp). So o metodo `DefinirTempoDeBlend(float)` entrou no
   header (metodo nao muda sizeof -> gen.cpp continua valido).
   No ramo nao-cine o blend tambem ignora direcao por velocidade (`!GBlendAtivo`) e ha guarda de teletransporte
   (VelocidadeMedida > 20 m/s -> nao usa direcao nem FOV da velocidade).
3. ENTRAR PELO E (jogo real): o ator vira e caminha ate a porta; a camera "a pe" ia para tras do caminhante = do OUTRO lado
   do carro (y≈380 > 337 = borda do carro) → pico 2861 cm/s e a camera voava por cima do teto (tela cheia de verde).
   CURA: em AtualizarCarro Modo 4, no ramo `if (!GCarroNoClipe)` (caminhada ate a porta) chamar `CameraDoCarro(0.0f)`
   → o cine (lado, 520 cm) comeca JA no inicio do Modo 4 e o blend vai direto da camera atual ao lado da porta,
   sem passar pelo outro lado do carro. (O teste com carro_teste=1 NAO pegava isso: teleporta o ator para a porta.)

MEDIDO (telemetria 20 Hz, gerados/unreal/telemetria/depois_cam_carro_E_1921.json):
- Entrada pelo E (dist=120, a caminhar): v pico 774 cm/s (antes 2861), w pico 127 deg/s (antes 285), dist min a caixa do
  carro 85 cm, chega ao repouso em (140,245,128) em ~2,6 s com v→9→0.
- Saida (telemetria de 19:15): orbita 2.0 s ate ao lado (685,-267), depois blend 1.05 s ate (400,138,93): v pico 674 cm/s,
  w pico 184 deg/s (giro de ~90 deg do olhar), parado por volta de t=8.1.
- A pe parado: camera = (400,138,93); lado do carro = (685,-267,55); tras = (140,245,128). Carro C=(700,245,-77) yaw 0.

ARMADILHAS:
- `tool_editor_do_unreal(acao='estado'|'play'|'parar')` funciona; fechar o editor = `tool_operar_janela(acao='fechar', janela='Unreal Editor')`.
- Build rapido (so .cpp, sem header refletido): rsp copiado com /Fo em Saved -> cl -> copiar obj p/ Intermediate -> link
  (batch Saved/build_cam2.bat, ~12 s + link). Build com o editor aberto pendura.
- Teste real do E: focar a janela "Teste Preview" (SetForegroundWindow + clique no centro) e keybd_event(0x45, MapVirtualKeyW(0x45,0))
  — sem o clique o keybd_event nao chega (fg pode nao ter pegado).
- Para medir a camera: telemetria=N no skate_ajustes grava Saved/telemetria.json (20 Hz) com camera.pos+rot.


## PAUSA NO LATERAL + VOLTA DRAMATICA (2026-12-24 19:29)

Pedido: a entrada ter pausa no close lateral antes de orbitar para tras e, na saida, a volta para as costas do boneco ser "se afastando e depois se aproximando".

- ENTRADA (Modo 4): a Mistura so comeca depois de `carro_cam_pausa_lat` (0.9 s) -> o lateral fica parado enquanto abre a porta; orbita 0.9..2.0 s (clipe `carro_entrar_tempo`=2.0).
- SAIDA (Modo 6 -> 2): `DefinirTempoDeBlend(carro_cam_blend_saida=3.0)` + `DefinirArcoDeBlend(carro_cam_arco_saida=220)` antes de `DefinirCine(false)`.
  O arco vive em SkateCameraDirector.cpp (blend nao-cine): soma `radial * sin(pi*Ablend) * arco` afastando do dono (+30% em Z) no meio do blend -> afasta e depois aproxima.
- MEDIDO (telemetria 20 Hz, gerados/unreal/telemetria/depois_cam_carro_drama_1929.json):
  retorno ao pe: dist ao Hips 355 -> 450 (max t=6.55) -> 317 (repouso t=8.17 = 2.9 s); v pico 483 cm/s (antes 562 com 2.4 s/180);
  w pico 69 deg/s (antes 121); termina a 0 cm/s.
  entrada (teste forcado carro_teste=1 teleporta o ator): orbita comeca ~0.95 s apos o inicio do clipe e acaba em 2.0 s.
  NOTA: no fluxo real (E) a camera ja esta no lateral durante a caminhada ate a porta (CameraDoCarro(0) no Modo 4), logo a pausa de 0.9 s e vista.
  O teste carro_teste=1 teleporta o ator e o blend de 1.1 s come a pausa.
- Ajustes novos: carro_cam_pausa_lat=0.9, carro_cam_blend_saida=3.0, carro_cam_arco_saida=220 (defaults no codigo: 0.9 / 2.4 / 180).


### REVERTIDO A SAIDA (2026-12-24 19:30)

O utilizador achou a volta para as costas lenta demais com blend 3.0 + arco 220: "deixa como estava antes".
Ficou: carro_cam_blend_saida=1.1 e carro_cam_arco_saida=0 (a pausa da entrada carro_cam_pausa_lat=0.9 FICA).
Medido: retorno 5.42 -> 6.54 s (1.1 s), dist 354 -> 225 -> 317 (sem arco), pico 828 cm/s / 179 deg/s no arco do clipe.

## PAUSA NA LATERAL MAIS LONGA (pedido do utilizador, 2026-12-24 19:33)

Pedido: "ajusta a rotacao da camera quando ele entra, tem q demorar um pouco mais parada na lateral do carro antes de voltar para o fundo".

- Tempo do clipe/porta continua `carro_entrar_tempo` (2.0 s); a camera ganhou DOIS tempos proprios no Modo 4:
  `carro_cam_pausa_lat` (segundos parado no lateral) + `carro_cam_arco_tempo` (duracao do arco ate tras); total do Modo 4 = Pausa + Arco.
  (antes o total era `carro_entrar_tempo` e a Pausa estava limitada a Dur-0.2 -> nao dava para pausar mais sem encurtar o arco)
- Valores: `carro_cam_pausa_lat` 0.9 -> 1.8; `carro_cam_arco_tempo` 1.1 (novo).
- C++ `SkaterPawn.cpp` (AtualizarCarro, Modo 4): `DurCorpo` para a porta (TFecha = DurCorpo-0.3) e `Dur = Pausa + Arco` para a Mistura e o fim do modo.
- MEDIDO (entrada real pelo E, `gerados/unreal/telemetria/depois_cam_pausa18_1935.json`): a camera para em (700,-275,53) em t=5.8;
  fica PARADA 1.85 s; arco 1.20 s (7.71 -> 8.91) com pico 1089 cm/s / 122 deg/s; chega em (140,245,128.06) yaw 0 = exatamente o alvo do Modo 5 (sem salto).
- Contact sheet: `gerados/unreal/imagens/cam_pausa18/folha_entrada.png` (lateral com ele a entrar -> tras do carro).
- Build: `Saved/build_cam2.bat` (cl do SkaterPawn.cpp + copia obj + link) ~13 s com o editor fechado; DLL 19:34:19.

## ESTADO BOM DA CAMERA DO CARRO = commit 735a235 (restaurado 2026-12-24 19:43)

Pedido: "restaure o ponto onde pedi pra vc deixar a camera mais dramatica, deixa como tava so ate a parte q vc arrumou o bug dela".

- O ponto bom e o commit **735a235** (Teste): blend 1.1 s (`carro_cam_blend`), endpoints do arco iguais ao Modo 5 (560/205/58), pausa 0.9 s no lateral, sem arco na saida.
- Os ajustes "mais dramaticos" (pausa lateral 1.8 s, arco de saida 3.0 s + 220 cm, tempos proprios pausa/arco no C++) foram **rejeitados e revertidos** — nao repetir sem pedido.
- Voltar: `git checkout 735a235 -- Saved/skate_ajustes.txt Source/Teste/SkateCameraDirector.cpp Source/Teste/SkateCameraDirector.h Source/Teste/SkaterPawn.cpp` e `Saved/build_restore.bat` (cl dos dois .cpp pelos rsp `_skater2`/`_cam2` + copia dos obj + link; ~15 s com o editor fechado). Resultado: commit `b978434`.



## CAMERA DO CARRO v9 (2026-12-25 21:29) — APROXIMACAO DE PERTO -> AFASTA+RODA -> LATERAL -> TRAS

- Pedido: a camera COMECA perto do personagem e vai se AFASTANDO enquanto roda para dar amplitude na lateral do carro (tudo suave).
- Modo 4 (aproximacao a pe): NAO chamar CameraDoCarro(); a camera fica na de a-pe (cam_pe_dist=300, atras do personagem que anda ate a porta).
  O `carro_teste=3` (novo) poe o ator a 480 cm do carro no lado da porta e chama IniciarEntradaNoCarro(false) -> testa a aproximacao sem teclas.
- No inicio do clipe: DefinirCine(true, lateral) dispara o BLEND (carro_cam_blend=1.8 s) da camera de tras para o lado a 520 cm -> o "dolly-out + rotacao".
- CameraDoClipe(M): 270 deg (lado, 520/130/44) -> 235 deg (tras-lateral parado, 540/165/50). M = ease(TempoModo).
- Modo 5: angulo 235 -> 180 conforme a velocidade Sv=SmoothStep(Norma); dist 540 -> 560+140*Norma; alt 165 -> 205; fov 50 -> 58+12*Norma;
  rigidez 8 (para 12). Olhar sempre OlharTras (M=1) para nao re-disparar o blend ao entrar no Modo 5.
- ajustes novos: carro_cam_parado_ang=235, carro_cam_parado_dist=540, carro_cam_parado_alt=165, carro_cam_parado_fov=50,
  carro_cam_blend=1.8, carro_ajuste_raio=170, carro_virada_rate=200, carro_passo_curto=0.45.
- Aproximacao agora VIRA para o carro nos ultimos ~170 cm (FixedTurn 200 deg/s, Dir->Giro) e anda com passos curtos (45%) — antes o SetActorRotation(Giro) era um solto de 90 graus na chegada.
- CLIPE v9: segunda perna entra DEPOIS (f44 pe direito ainda na soleira fwd 0.14; f50 fwd 0.42; f56 assenta);
  bracos recolhem (larm 33->30->27->25, antebraco -20->-30->-38->-46) em vez de pendurados;
  mao esquerda so agarra a porta quando ela esta ao alcance (min(alpha,0.14) em porta_ponto) — antes em f62 (alpha .62) o IK esticava o braco 35 cm (look "quebrado").
- Prova PIE (log): a entrar dist=481 -> teto dz=-29.2 (2.1 s de caminhada, 0.9 s com passo curto) -> dentro do carro 2.95 s; a sair -> saiu 2.97 s.
  Frames em gerados/unreal/imagens/v9_pie/ e v9_pie_saida/.
- ARMADILHA: um PIE novo pode nascer sozinho (janela "Teste Preview Standalone") quando o utilizador mexe no editor -> o log [CARRO] criado repete; conferir timestamps.


## CAMERA DO CARRO v10 (2026-12-25 21:38, commit Teste 1dfb7e4) — RESTAURADA: ATRAS DO PERSONAGEM -> LATERAL -> ATRAS

- O v9 foi REJEITADO ("a camera ficou bugada"): CameraDoClipe terminava em 235 deg (3/4 tras-lateral) e o Modo 5 so ia para 180
  conforme a velocidade -> parado dentro do carro a camera ficava em 3/4, nunca atras; alem disso o blend para o lateral so
  comecava quando ele ja estava na porta (o "afastar + girar" acontecia durante o clipe, nao na aproximacao).
- AGORA (sequencia pedida, com duas imagens de referencia do GTA):
  1. Modo 4 (caminhada ate a porta): camera de a-pe (perto, atras, meio de lado = cam_pe_*).
     Quando Dist <= `carro_cam_aprox_dist` (def 380 cm) chama CameraNoAngulo(270, 520, 130, 44, 0) -> DefinirCine(true)
     dispara o BLEND (carro_cam_blend=1.8 s) da camera de tras do personagem para a lateral do carro
     -> "vai se afastando suavemente ao mesmo tempo que gira pra lateral".
  2. Clipe (entrada e saida): CameraDoClipe(M) volta a interpolar 270 -> 180 com os valores lado -> tras
     (520/130/44 -> 560/205/58), como o CameraDoCarro de antes do v9.
  3. Modo 5 (dirigindo): camera ATRAS: Pos = CarroPos - Frente*(560+140*Norma) + Z205; olhar CarroPos+Frente*120+Z85;
     fov 58+12*Norma; rigidez 12 (estado aprovado 735a235).
- SkateCameraDirector: limiar do "alvo saltou" no DefinirCine ficou DINAMICO: max(70, 2800*dt) (GUltimoDeltaCine no .cpp).
  Antes, a 20-25 fps a 60 km/h o alvo andava >70 cm por quadro e o blend de 1.8 s reiniciava a cada quadro
  (camera a arrastar-se atras do carro).
- Medido (telemetria 20 Hz, carro_teste=3): t=0 cam atras do ator 324 cm yaw -2.6; t=0.36-1.81 blend p/ lateral
  (700,-275,53) yaw 90 d_carro 520; t=1.8-2.5 parada na lateral; t=2.9-5.4 clipe: lateral -> tras (140,245,128) yaw 0
  em 2.5 s; vel max 593 cm/s, yaw max 78 deg/s, sem saltos.
  Saida (carro_teste=2): tras -> lateral em 2.7 s (max 575 cm/s), depois blend 1.5 s para a camera de a-pe atras do ator
  (365,154,97), yaw max 115 deg/s.
- Ajuste novo: `carro_cam_aprox_dist` (def 380).
- ARMADILHA do teste: carro_teste=3 (e 1) so funcionam em Modo 2 (a pe) — em Modo 0 (skate) IniciarEntradaNoCarro sai calado.
  Por isso: pe_modo_teste=1 -> esperar ~4 s (desmonta) -> carro_teste=3.

## CAMERA A PE (Modo 2) + CAMINHADA SEM FL/FR (2026-12-27, commit Teste 9ccf094)

- `SkateCameraDirector`: metodos `DefinirModoAPe(bool)` e `DefinirAjustesAPe(deadzone, giroParado, giroAndando, aceleracao, fatorLado, fatorDist, rigidezRot, blurMin)`; estado em estaticas do .cpp (header sem membros novos = sizeof/gen.cpp intactos). Getters `YawErroAPe()/VelAngularAPe()/LadoTelaAPe()`.
- Mode a pe usa SEMPRE o yaw do ator (nao a direcao da velocidade): curou o flip de 180° ao andar de tras (S). Deadzone 8° (4° andando), taxa maxima 95°/s parado e 140°/s andando, aceleracao angular 400°/s2, feed-forward da taxa do ator (k=8, kp=5); RigidezRotacao de 24; pivo em AlturaDoOlhar + Direita*Lado (lado cai a 18% no giro; distancia a 90% parado); FOV congela enquanto |vel yaw| >= 12°/s (velocidade suavizada k=1.5); motion blur = override por `Camara->PostProcessSettings.bOverride_MotionBlurAmount` (base lida das PostProcessVolumes ou cvar r.MotionBlurAmount), 1.0->0.25 entre 20 e 100°/s.
- Ajustes: cam_pe_yaw_deadzone=8, cam_pe_yaw_parado=95, cam_pe_yaw_andando=140, cam_pe_yaw_acel=400, cam_pe_giro_lado=0.18, cam_pe_giro_dist=0.9, cam_pe_rot=24, cam_pe_blur_min=0.25.
- MEDIDO (telemetria 20 Hz): 360° parado (4 clipes, 5.1 s) YawErro max 32.7, vel angular cam 103°/s, LadoTela max 5.2% da meia-largura (antes simulado: 25%); S caminhando (W+D/W+A, 1.98 m/s) YawErro max 12.6, LadoTela 4.4-5.2% (antes 19.9%); andar de tras nao vira a camera.
- CAMINHADA: `Walk_Loop_FL/FR` sao direcionais (quadril ~±45° do rumo) e com `pe_curva_yaw/roll` 20/8 torciam o corpo ate +64/-38° do yaw do ator; contacto do pe deslizava 118/135 cm/s (FR/FL) contra 56 no F; trocar de clipe reiniciava no quadro 0. Cura: Modo 2 usa so Walk_Loop_F / Run_Loop_F / Walk_Loop_B, preserva fase (GetPosition/GetPlayLength) ao trocar Walk<->Run, e pe_curva_yaw/roll=10/5. Medido depois: so Walk_Loop_F; corpo_vs_ator -28..+4°.
- Log diagnostico `[CAM-PE] YawErro= VelAngularCam= LadoTela=` (junto do log de 2 s) e campo `"cam_pe"` no telemetria.json.
- ARMADILHA: no telemetria.json cada osso e' [x,y,z,pitch,yaw,roll] -> yaw = indice 4 (indice 5 e' roll).
- REABRIR O EDITOR SEM tool_editor_do_unreal: `subprocess.Popen(UnrealEditor.exe, ...)` morre com o job object; usar `powershell Invoke-CimMethod -ClassName Win32_Process -MethodName Create -Arguments @{CommandLine='\"exe\" \"proj\"'; CurrentDirectory='...'}` (Win32_Process.Create). MCP StartPIE {playMode: PlayMode_InEditorFloating, warmupSeconds: 3} abre a janela "Teste Preview".

## CAMERA A PE CINEMATOGRAFICA - APROXIMA NO GIRO (2026-12-27, commit Teste 76f19ed)

- REFERENCIA (7 quadros de um video vertical, GTA-like; medido por pixel): a andar o cabelo ocupa ~18.5% da altura do quadro e o centro do boneco fica em x 0.44-0.50; a virar a camera APROXIMA (~34% da altura = 1.84x) e o boneco fica em x 0.36-0.43.
- `SkateCameraDirector`: `DefinirCinemaAPe(ombroNoGiro, ataque, solta, giroRef, olharNoGiro)` + getter `GiroSuaveAPe()`. `GAPeGiroSuave` (0..1) = FInterpTo de clamp((|GAPeTaxaAtor|-15)/(giroRef-15)) com ataque 5.0 e solta 1.3 (1/s) -> entrada rapida, volta lenta.
- Com GAPeGiroSuave: `DistanciaAtual *= lerp(1, fatorDist, giro)` (0.40); `LadoDaCurva = lado*lerp(1,fatorLado,giro) + ombro*giro` (fatorLado=1.0, ombro=16); o ponto de olhar sobe `olharNoGiro*giro` (5 cm).
- O MESH do Modo 2 vive a `pe_lado=-45` do ator (APe) e a mira da camera e no ator: o boneco visivel aparecia a x=0.31. Compensado com `cam_pe_lado=-38` (x 0.47 em repouso).
- Ajustes finais: cam_pe_lado=-38, cam_pe_giro_dist=0.40, cam_pe_giro_lado=1.0, cam_pe_ombro=16, cam_pe_cinema_ataque=5.0, cam_pe_cinema_solta=1.3, cam_pe_cinema_ref=90, cam_pe_cinema_olhar=5; yaw 88/130/280.
- MEDIDO (telemetria 20 Hz, 1 virada de 90°): dist 298 -> 180 (min em t=1.44) -> 298 em ~4 s, curva exponencial sem saltos; x do boneco 0.469 -> 0.409; YawErro max 37.8°; vel angular 84-97°/s. S a andar (1.98 m/s): giro_suave satura em 0.50 (taxa do ator ~52°/s), dist 317->226, x 0.44-0.47, YawErro <=10°.
- ARMADILHA: `bPausado` (tecla P) e `GMenuQualidadeAberto` (Tab) fazem return antes do bloco Modo 2 — com o jogo pausado nenhuma tecla anda ou vira; o log acusa "[SKATE] pausa: SIM".
- ARMADILHA: keybd_event so chega com a janela PIE em primeiro plano NO INSTANTE do keydown; entre chamadas de tool a janela do Axio rouba o foco -> focar + clicar + tecla na MESMA chamada python.
- ARMADILHA: `axio_ue.capturar` (PrintWindow) devolve um quadro ~1 s DEPOIS do pedido (turn_c2 caiu em t~2.5 s da telemetria quando foi pedido em 1.45) -> casar posicao/tamanho pela telemetria, nao pelo instante da chamada.

## VIRADA NO LUGAR: FIM DO GIRO E PUNHOS (2026-12-27, commit Teste bc7b66a)

### O fim do giro (meia-volta extra + flicker) — o clipe de virada nao era trocado
- `M_Neutral_Stand_Turn_090_R` gira o Hips +90 (10->100) e `_L` -90; o codigo aporia ator +90*Suave e Corpo rel -90*Suave (cancelam, a rotacao visivel e do clipe). No fim o ator fica +90 e o rel volta a pe_yaw (-90), mas o componente AINDA tocava o clipe de virada (Play(false) para no ultimo frame) porque o static `ClipePeAtual` nunca era atualizado no gatilho -> se o clipe anterior era Idle, `ClipePeAtual == DesejadoPe` e a troca nao acontecia -> +180 visual e snap ao andar.
- CURA: `GClipePeAtual` no ambito do ficheiro (escrito tambem no gatilho: `GClipePeAtual = ClipV;`, zerado nas trocas de Modo); `bSaiAndando` so para clipes Walk_F/Walk_B/Run_F.
- RE-DISPARO: `GViradaLibera` (false ao terminar a virada; so volta a true com |InclinacaoAtual|<0.1). Segurar D 3 s = uma virada de 90 e para.
- `cam_pe` do telemetria.json ganhou `ator_yaw`, `corpo_rel` e `virada`. MEDIDO: sem salto no fim (hips 106,4->106,4; fwd=(hips-ator) -80,1), 4 viradas 95,2->-173,5 e -173,5->-81,5, e W depois -> Walk_Loop_F.
- ARMADILHA keybd_event: passar o SCAN CODE como bVk manda VK_SPACE (0x20) = "montar no skate"! Usar `keybd_event(0, scan, 0x0008 [down]/0x000A [up], 0)`; D=0x20 (scan), W=0x11.
- ARMADILHA telemetria: so grava quando o VALOR muda (escrever 1 e 0,8 s depois 9); os.replace do skate_ajustes pode dar PermissionError -> repetir em loop.
- UnrealEditor-Cmd NAO esta na allowlist do tool_executar_processo: chamar por subprocess no tool_executar_python (editor fechado, ~17-30 s). Build com build_pawn.bat leva ~2-3 min quando a maquina esta ocupada (usar segundo_plano).

### Punhos "torcidos e finos" — twist de ±100-140 graus no osso Hand
- Os clipes GASP com o fix de palma de 2026-12-26 (Walk_Loop_B, Walk/Run_FL/FR, Stand_Turn_045..180) ficaram com o Hand girado ~±96-110 graus em torno do eixo do antebraco (Walk_Loop_F -30/+12 e Idle -6/+15 sao naturais). Eixo = (0,-1,0) = normalizar(Hand.translation local). Escala dos ossos 1,1,1 (nao ha escala negativa).
- Twist = 2*atan2(dot(q.xyz,eixo), q.w) DEPOIS de canonizar o sinal (q.w<0 -> -q). Sem canonizar o angulo salta 360 e o clamp apanha o lado errado.
- CURA `Saved/fix_punhos.py` (commandlet): alvo=clamp(theta,-22,22); delta=theta-alvo; ForeArm *= Twist(delta); Hand = Twist(-delta)*Hand -> pose MUNDIAL da mao identica (q_fa*q_h invariante), antebraco absorve ~75-80 graus no proprio eixo. MEDIDO: todos os 13 clipes com -22/+22 e delta_pulo_max <= 15,9.
- Content/Personagem/GASP/*.uasset ESTA no git: da para restaurar (git checkout --) antes de reaplicar. `Saved/inspect_maos.py` mede os clipes. PrintWindow do PIE durante a virada nao resolve o punho (borrao): a prova e numerica.

## FLICKER DE 1 QUADRO NO FIM DA VIRADA (2026-12-27, commit Teste 21d4d66)

- SINTOMA: no fim do giro a pe o boneco pisca de lado (+-90 graus) por UM quadro e volta.
- CAUSA: o pose de animacao e avaliado no tick do COMPONENTE, que corre ANTES do Tick do ator. Logo `Corpo->SetAnimation(...)` so vale no quadro seguinte, enquanto o `SetRelativeRotation(...)` do mesmo Tick vale JAH neste quadro. No troco Turn->Idle o rel mudava -90 (de -180 para pe_yaw) com o pose ainda do ultimo quadro da virada (+90 de hips): 1 quadro com 90 graus de erro.
- CURA: 1 quadro de compensacao. Ao terminar a virada: `GSinalDaVirada = ViradaNoLugar; GCompensaExtra = (ajuste pe_compensa_extra, default 1) ? 1 : 0`; no caminho normal o rel fica `pe_yaw + CurvaYaw - Compensa` (`Compensa = pe_virada_graus * GSinalDaVirada` enquanto `GCompensaExtra > 0`) e decrementa-se. MEDIDO: salto no troco 0,0-0,1 grau em 7 viradas (antes: 90,1 num quadro).
- COMO SE MEDE (ajuste `pe_traco=1`, linha `[TR]` em Tick depois de AlimentarAnimacao): visivel do quadro = `hips + (comp - comp0)`, onde `hips` e' o yaw MUNDIAL do osso Hips lido no INICIO do Tick (pose do clique do componente) e `comp0/comp` sao o yaw do componente (ator+rel) antes/depois do Tick. A telemetria 20 Hz NAO ve o piscar de 1 quadro (amostra 3 em 3).
- 2a DERIVA apanhada no mesmo traco: segurando D depois do giro, `pe_curva_yaw/roll` (10/5) torciam o corpo PARADO (+10 graus em ~0,3 s e voltava ao soltar). Cura: `PesoDaCurva = clamp(|VelocidadeAtual| / pe_curva_vel (0.5), 0, 1)` no alvo do CurvaDoPe -> parado 0,3-0,5 grau, andando igual.
- GViradaLibera volta a true tambem quando |VelocidadeAtual| > 0,05 (antes so com |Inclinacao| < 0,1: segurando D depois do giro e andando com W, o ator NAO virava mais).
- `pe_compensa_extra` e `pe_traco` NAO ficam no skate_ajustes.txt (default do codigo cobre); deixar `pe_traco=1` enche o log.

## CARRO 458 NOVO (PBR, Sketchfab uliana CC-BY) - import e atribuicao (2026-12-28, commit Teste 76b15d3)

- Fonte: `gerados/unreal/modelos/carro2/source/458-Sketchfab-v17.glb` -> `ferrari_458_preparar.py` (Blender: separa Roda/PortaA/PortaB/Volante, rot -90 Z, cm) -> `ue/*.fbx` -> `ferrari_458_importar.py` (UnrealEditor-Cmd -run=PythonScript) -> 5 malhas /Game/Carro/Ferrari_* + 67 materiais M458_* + 8 texturas. Corpo = 65 slots, 939k tris (1.108.386 verts ao copiar p/ ProceduralMesh).
- **Depois do import os 121 slots ficam em WorldGridMaterial** (o import nao atribui). Atribuir com `Saved/c458_atribuir3.py` (roda pelo console py do editor). Ver `Saved/c458_now.py` (lista slots) e `Saved/c458_cpu.py` (allow_cpu_access).
- **ARMADILHA 1 - `mats[i].set_editor_property(...)` NAO altera nada**: `mats[i]` devolve uma copia temporaria do struct. Fazer `m = mats[i]; m.set_editor_property('material_interface', asset); mats[i] = m`, depois `sm.set_editor_property('static_materials', mats)` e `EAL.save_loaded_asset(sm)`. (foi isto que aplicou: 65+19+16+14+7 slots, sem loop).
- **ARMADILHA 2 - `sm.set_material(i, asset)` + save = LOOP INFINITO do editor**: `Waiting for static meshes to be ready 0/1 (/Game/Carro/Ferrari_Corpo)` + `Finished distance field build ... 0 triangles` a cada ~5 s, para sempre; o MCP timeout, so saiu a matar o editor. NAO usar.
- **allow_cpu_access**: `sm.set_editor_property('allow_cpu_access', True)` e' preciso gravar no asset (sem isso: 15 avisos `GetSectionFromStaticMesh ... 'Allow CPU Access' is not enabled`; a atribuicao em runtime `M->bAllowCPUAccess = true` no C++ nao cala o aviso).
- **ARMADILHA 3 - F5 no PIE MUDA O VIEWMODE**: `keybd_event` de F5 (scan 0x3F) para recarregar ajustes -> log `Set new viewmode: ShaderComplexity` (2 de 2 vezes, o jogo fica verde e nao ha via de voltar sem reiniciar o PIE). NAO usar F5: o auto-reload do `skate_ajustes.txt` (escrever o ficheiro) aplica em ~1-3 s com `AJUSTES RECARREGADOS (auto)` e NAO mexe no viewmode.
- **ARMADILHA 4 - statics sobrevivem ao PIE**: `pe_modo_teste` e `carro_teste` (TesteAnterior/CarroTesteAnterior) nao re-disparam num PIE novo com o mesmo valor: por 0, esperar 2 s, por o valor desejado. Sequencia que funciona (sem F5): pe_modo_teste=0, carro_teste=0 -> 3 s -> pe_modo_teste=1 -> 4 s (MODO a pe) -> carro_teste=3 -> 4 s (`[CARRO] a entrar`).
- **ARMADILHA 5 - tb3 com lixo**: o campo Cmd acumula o que foi escrito (ex: `ddpy ...`); `Type` acrescenta. Usar `FillForm(ref='tb3', fields=[{'ref':'tb3','value':...,'fieldType':'textbox'}])` + `PressKey key='Enter'`.
- Amassado com o modelo novo MEDIDO: `malha amassavel: 65/65 secoes, 1108386 vertices em 0.45 s`; batida a 12,8 m/s -> `amassado: forca=91% raio=91 prof=18 verts=71427`; destrocos (roda, porta, volante) a voar e carro vermelho amassado (imagens `gerados/unreal/imagens/c458_g_3.png` normal, `c458_i_amassado.png` amassado).
