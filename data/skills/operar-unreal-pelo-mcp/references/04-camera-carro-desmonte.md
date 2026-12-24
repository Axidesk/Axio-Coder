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
