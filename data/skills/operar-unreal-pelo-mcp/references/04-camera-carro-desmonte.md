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
