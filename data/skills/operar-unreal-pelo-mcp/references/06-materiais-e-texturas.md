# 06 Materiais e texturas (asfalto, PBR, faixas, import por script)

Medido a 2026-12-24 (asfalto do projeto Teste, UE 5.8).

## Receita do asfalto que ficou no jogo

- **Texturas em `Teste/Texturas/`** (ficam fora do Content; importadas por script):
  `asphalt_diff.jpg` 2048², `asphalt_nor_dx.png` (O normal do Poly Haven e GL: **flip no canal G** para virar DirectX), `asphalt_rough.jpg`,
  `asphalt_macro.png` (ruido tileable 512² gerado por soma de senos com frequencia inteira).
- **Import + material por script**: `gerados/unreal/scripts/criar_asfalto.py` + `.bat` (copia em `Teste/Saved/criar_asfalto.bat`).
  Corre com `UnrealEditor-Cmd.exe <uproject> -run=PythonScript -script=<py> -unattended -nosplash -stdout` (editor FECHADO; ~40 s).
  O script escreve `Teste/Saved/asfalto_mat.json` com o resultado (ok/erros) — ler esse ficheiro em vez de confiar no exit code.
- **ARMADILHA do caminho no .bat**: `set SCRIPT=D:\Dropbox\2 - Startup\...` chega ao UE com `\2` virado 0x02 (`D:/Dropbox\u0002 - Startup`) e o python nao carrega.
  Use **barras para a frente** no `-script=` (`D:/Dropbox/2 - Startup/...`) — foi a cura.
- **Textura TC_MASKS** (roughness/macro): o sampler do material TEM de ser `SAMPLERTYPE_MASKS`. Com `SAMPLERTYPE_LINEAR_COLOR` a compilacao falha:
  `Sampler type is Linear Color, should be Masks` e o jogo cai no Default Material (o chao vira xadrez!).
- **`recompile_material()` devolve lista de erros vazia mesmo quando o material falha no arranque** — a mensagem real sai no log do PIE
  (`LogMaterial: Warning: Failed to compile Material for platform PCD3D_SM6, Default Material will be used in game` + as linhas seguintes com a causa).

## M_Asfalto (o que faz)

- UV por **WorldPosition** (ComponentMask R,G) / `EscalaDetalhe` (300 cm = 3 m por tile). Duas amostras da diff em escalas diferentes
  (`EscalaDetalhe` 300 e `EscalaQuebra` 470 + offset (0.37,0.61)), misturadas pelo ruido macro (`EscalaMacro` 1500) — quebra o tiling em retas longas.
- Macro tambem modula brilho (0.78..1.18) e roughness (0.80..1.12, clamp).
- Normal map so na amostra A; Tinta (VectorParameter) multiplica a cor final.
- **Faixas desenhadas NO material** (Custom node `faixa_cor` e `faixa_ruga`, inputs W=WorldPos, Mac, ...):
  - borda branca: `1 - saturate((abs(abs(y)-320)-6)*0.5)` → linha de 12 cm com AA de 2 cm, a 3.20 m do centro;
  - centro tracejado amarelo: `(1 - saturate((abs(y)-7)*0.5)) * step(frac(x/900), 0.511)` → 14 cm de largura, 4.6 m de traco a cada 9 m;
  - desgaste: `saturate(0.45 + Mac)` multiplica as duas mascaras (pintura comida pelo ruido macro).
  - `faixa_ruga` baixa a roughness da pintura para 0.55.
- **A rua passou a ser UM cubo so** (326 m x 7.5 m x 0.2 m, mesmo pitch `InclinacaoDaRua`) — os 40 segmentos de 8 m deixavam uma linha escura em cada emenda (vista a olho no PIE).
  Como `AlturaEm(x)` e linear, um cubo unico fica na mesma superficie e o material e world-aligned (sem esticamento).

## Decals: o que foi medido (e por que as faixas foram para o material)

- `ADecalActor` criado por C++ com `DecalSize` = meia-extensao: `CalcBounds` usa `DecalSize` como BoxExtent e o shader (DeferredDecal.usf) faz
  `clip(OSPosition.xyz+1)` / `clip(1-OSPosition.xyz)` com `OSPosition` em [-1,1] → a caixa e ±DecalSize. Teste com (60,150,150) deu um quadrado de 3 m x 3 m.
- **O que NAO funcionou**: um decal com `DecalSize = (30, 7, 306)` (a ideia: 60 cm de profundidade, 14 cm de largura, 6.12 m de comprimento) apareceu como
  um borrao de ~60 cm x 14 cm — a pegada foi sempre X x Y = (30,7)*2 e o eixo longo nao se via no chao, tanto com a rotacao por quaternion
  (`Inclinacao.Quaternion() * FRotator(-90,0,0).Quaternion()`) como com `FRotationMatrix::MakeFromXZ(ParaBaixo, AoLongo)`.
  Hipotese mais provavel (nao fechada): o eixo de projecao/UV efetivo nao e o X local como a formula sugere; ficou por resolver.
- Outras coisas medidas: `FadeScreenSize` default 0.01 apaga decais pequenos em tela (`CalculateDecalFadeAlpha`; 0 desliga o fade);
  decal tambem projeta em skeletal mesh/carro — `bReceivesDecals = false` no Corpo, nas partes do pawn (`CriarParte`) e nas do carro (`ParteDoCarro`)
  (essa parte ficou no `SkaterPawn.cpp` e e util se um dia voltar a usar decals).
- **Decisao**: as faixas ficaram no material (acima). Zero atores extra, zero z-fighting, e o desgaste acompanha o ruido macro.

## Como conferir depois de mexer no material

1. Editor fechado -> correr o `.bat` -> ler `Saved/asfalto_mat.json` (ok + erros).
2. Abrir editor -> play -> ler no `Saved/Logs/Teste.log` as linhas `[ASFALTO] material da rua: M_Asfalto` e `faixas desenhadas no material`;
   se houver `Failed to compile Material` a seguir estao as linhas com a causa.
3. `tool_capturar_print(janela='Teste Preview')` e olhar o chao (zoom por recorte com PIL quando a duvida for textura).


## PASSEIO, MEIO-FIO 3D INSTANCIADO E DECALS DE SUJEIRA (2026-12-24)

### Texturas CC0: Poly Haven (API publica, sem chave)
- Lista: GET https://api.polyhaven.com/assets?t=textures -> {id: {name, categories, dimensions}}; filtro por categoria/nome.
  Miniaturas: https://cdn.polyhaven.com/asset_img/thumbs/<id>.png?width=256 (montar uma folha com PIL e olhar antes de escolher).
- Mapas: GET https://api.polyhaven.com/files/<id> -> [mapa][resolucao][formato]["url"].
  Uteis: "Diffuse" (jpg), "nor_dx" (png — JA e DirectX, nao virar o G), "Rough" (jpg). "nor_gl" precisa de flip do G.
- Escolhidos: concrete_pavement (lajes de cimento com juntas, passeio) e brushed_concrete (meio-fio).
  Ficheiros em Teste/Texturas: passeio_{diff,nor_dx,rough} e meiofio_{diff,nor_dx,rough} (2k).
- Ruido macro: reusa T_Asfalto_Macro (512^2; media 0.47, std 0.22, p5 0.11, p95 0.81).

### M_Passeio (calcada)
- Receita do M_Asfalto (WorldPosition.xy / EscalaDetalhe=200; macro /1400; sujeira /230), MAS sem cruzar duas
  amostras da diff: a textura e um padrao (lajes com junta) e duas escalas duplicariam as juntas.
  A quebra vem so do macro (brilho 0.80..1.16, roughness x0.85..1.15).
- Custom `sujeira_calcada`: escurece 45% onde |W.y| esta a menos de ~60 cm do meio-fio
  (perto = saturate(1-(|y|-400)/60)) modulado pelo macro + manchas.
- A calcada passou a ser UM cubo por lado (326 x 2.30 x 0.30 m, centro Y = +-(3.75+0.24+1.15), topo = AlturaEm+0.22).

### SM_MeioFio (bloco 3D real, Blender -> FBX)
- gerados/unreal/scripts/blender_criar_meiofio.py (blender.exe -b -P ...): perfil chanfrado
  24 cm x 30.6 cm x 98.5 cm (face da estrada em -Y local, chanfro 4.5 cm, bevel 4 mm), UV por projecao de caixa
  EM METROS, FBX em gerados/unreal/modelos/meiofio.fbx.
- Import por script (AssetImportTask + FbxImportUI FBXIT_STATIC_MESH + Interchange FBX=0) -> /Game/Cenario/SM_MeioFio.
  Extent medido no asset: (49.25, 12.00, 15.30) = 98.5 x 24 x 30.6 cm (escala certa).
- Nanite: no commandlet (-run=PythonScript) get_editor_subsystem(StaticMeshEditorSubsystem) devolve None.
  O que funciona: malha.set_editor_property("nanite_settings", ns) com ns.enabled=True + save_loaded_asset
  (see gerados/unreal/scripts/ligar_nanite_malha.py).
- HISM no C++ (SkateWorldBuilder.cpp ConstruirRua): NewObject<UHierarchicalInstancedStaticMeshComponent>(this),
  SetupAttachment(RootComponent), SetMobility(Movable), RegisterComponent — SEM membro UPROPERTY no header
  (mexer no header muda sizeof e obriga a recompilar Module.Teste.gen.cpp).
  640 instancias (2 lados x 320, passo 1.0 m), yaw base 0 (+Y) / 180 (-Y), jitter yaw +-0.3 graus, Y +-0.4 cm.
  Rotacao: Q = Inclinacao.Quaternion() * FQuat(FRotator(0, Yaw, 0)) — NAO somar yaw ao rotator da inclinacao
  (inverte o pitch e o bloco inclina para o lado errado).

### M_MeioFio — DUAS ARMADILHAS MEDIDAS (2026-12-24)
1. BANDEIRAS DE USO: com Nanite + InstancedStaticMesh o log do PIE diz
   "Material ... missing usage flag Nanite! Default Material will be used in game" e "missing usage flag InstancedStaticMeshes!".
   O material tem de ter used_with_nanite=True e used_with_instanced_static_meshes=True (set_editor_property), recompilar e salvar.
2. ESCALA DO UV: o UV do mesh do Blender esta em METROS (0..0.985) -> EscalaDetalhe = 2.5 (textura cobre 2.5 m), NAO 250.
   Com 250 o bloco mostrava ~8 pixeis da textura e o utilizador viu logo ("meio fio ta com a textura errada").
   Regra: WorldPosition (cm) divide por cm; UV de mesh (metros) divide por metros.

### Decals de sujeira (M_SujeiraDecal) — shader e o que funcionou
- DeferredDecal.usf: OSPosition e a posicao no box local [-1,1]; DecalUVs = (DecalVector.z, DecalVector.y)
  -> UV.x = eixo Z local (comprimento), UV.y = eixo Y local; DecalFading = saturate(4-4*abs(osx*2-1)) (simetrico).
  DecalSize.X = meia profundidade; .Y e .Z = meias exensoes da imagem.
- Rotacao: FRotationMatrix::MakeFromXZ(-Normal, AoLongo).ToQuat().
  Para o gradiente "junto ao meio-fio" ser sempre v=1: AoLongo = +Forward no lado +Y e -Forward no lado -Y.
- Material: TextureCoordinate tem u_tiling/v_tiling (usar para o ruido).
  opac = saturate((n-Thresh)*Gain) * eu(fade nos fins) * gv(gradiente para o meio-fio).
  Final: Thresh 0.26, Gain 3.0, Intensidade 0.95, CorA (0.018,0.014,0.010), CorB (0.060,0.047,0.032), Rugosidade 0.95.
  (A sujeira tem de ser BEM mais escura que o asfalto (~0.11 linear): com 0.03..0.07 e alpha 0.35 nao se via nada.)
- 75 decais: 51 na juncao (4.4..8.4 m de comprimento, 0.6..0.92 m de largura, centro |y| = 3.75-0.45*MeiaLarg)
  + 24 manchas no passeio (0.9..1.9 m). DecalSize=(30, MeiaLarg*100, MeiaComp*100) cm; FadeScreenSize=0.
- TRUQUE DE DIAGNOSTICO: para provar que o decal desenha, reconstruir o material em cor viva
  (CorA=CorB=(1,0,0.6), Thresh=-0.5, Gain=1, Intensidade=1) e olhar o PIE. Se o vermelho aparece, o problema e so cor/alpha.
- ADecalActor em 5.8: o componente e Decal->GetDecal() (nao existe GetDecalComponent()).
- Scripts: gerados/unreal/scripts/criar_passeio.py (v1), criar_meiofio_material.py (M_MeioFio final),
  criar_sujeira_decal.py (M_SujeiraDecal final), ligar_nanite_malha.py, blender_criar_meiofio.py.

### Como olhar / armadilhas de processo
- A camera do gameplay mira ao longo da rua -> a calcada e vista a rasante. Para avaliar: tecla A ~1.25 s (virar)
  + W ~1.5 s (andar para cima da calcada) e capturar a janela "Teste Preview". Ao longe a textura fica lisa por mipmap.
- tool_substituir_texto/lote RECUSA escrever fora da pasta do projeto aberto (Teste vive noutro disco): editar via tool_executar_python.
- Build manual do builder: Saved/build_builder.bat (+ _builder.rsp com /Fo -> Saved\_builder.obj e copia por cima do obj oficial):
  ~15 s com o editor fechado, log em Saved/build_builder.log.
- Todo ciclo de material custa: parar PIE -> fechar editor -> UnrealEditor-Cmd (~16 s) -> abrir editor (~25 s) -> play.

## LUZ DE POR DO SOL: CONTRASTE QUENTE/FRIO SEM "TUDO LARANJA" (medido 2026-12-24 22:15-22:30)

Sintoma: a cena inteira (rua, calcada, ceu, nuvens) saturada de laranja e sem sombras frias.
Onde: `ASkateWorldBuilder::AjustarNuvens()` le `Saved/nuvens_ajustes.txt` (chaves novas lidas no BeginPlay).

ALAVANCAS QUE RESOLVERAM (ordem de impacto):
1. sol_pitch -4 -> -10 graus: com o sol a 4 graus a transmittancia da atmosfera tinge TUDO de laranja.
   Com -10 o ceu ganha azul no zenite e o sol fica dourado.
2. `Ceu->SetRealTimeCapture(true)` + `Ceu->SetLightColor(FLinearColor(CeuR,CeuG,CeuB))` (0.62, 0.82, 1.25)
   O codigo antigo forcava `bRealTimeCapture=false` (cubemap velho/laranja). Skylight frio = sombras frias.
3. Atmosfera: `SetSkyLuminanceFactor` (0.45, 0.78, 1.45); rayleigh 0.020 (era 0.0331); mie 0.003.
4. Nuvens: `CloudScatteredLuminanceScale` (1.05, 1.05, 1.15) (era 1.8, 1.1, 0.75 = nuvem laranja).
5. Neblina: `SetFogHeightFalloff(0.25)`, `SetStartDistance(500)`, `SetFogMaxOpacity(0.85)`,
   `SetFogInscatteringColor(0.16,0.24,0.38)` fria, `SetVolumetricFogAlbedo(FColor(150,170,205))`,
   `SetSkyAtmosphereAmbientContributionColorScale(FLinearColor(0.55,0.85,1.5))`. densidade 0.0035, g(espalhamento) 0.5.
6. Pos-processo (em AjustarNuvens, sobre o PostProcessVolume):
   `ColorGainShadows = SombraGanho*(SombraR,SombraG,SombraB)` = 1.02*(0.80,0.98,1.22) -> sombras FRIAS (antes era 1.20*(1.0,0.9,0.78) quente);
   `ColorOffset = PretoOffset*(0.70,0.94,1.30)` com PretoOffset 0.004 (antes 0.028 laranja levantava os pretos);
   `ColorSaturation` 0.86 e `ColorContrast` 1.12 uniformes; `WhiteTemp` 7600 (`bOverride_WhiteTemp`) esfria o branco global;
   Bloom: `BloomIntensity` 0.25, `BloomThreshold` 3.2, `BloomSizeScale` 1.4 (antes 0.55/2.2/2.0 = sol estourado);
   Exposicao: `bOverride_AutoExposureMethod=AEM_Manual` + AutoExposureBias -1.85 (travada, nunca pulsa).
7. Luz de preenchimento (so no personagem, canal 1): cor fria (0.78,0.90,1.08), 8000 cd, cone 50 (o quente 16000
   achatava o volume; o sol de tras da o rim light quente).
8. Asfalto: variacao de rugosidade maior no M_Asfalto (lerp 0.62..1.22 em vez de 0.80..1.12) + `Specular` 0.30.
   Calcada/meio-fio: `Specular` 0.22 e piso de rugosidade via `MaterialExpressionMax(rough, RugaMin)` (0.78 / 0.74)
   -> tira o brilho de "espelhado/plastico" na rasante. (Specular default do UE e 0.5.)

HORIZONTE: `ConstruirHorizonte()` apos `ConstruirMar()` (fora do GOculturarProximos): 14 morros = `/Engine/BasicShapes/Sphere`
escalados (R*2, R*2, H*1.6) com centro em z=-72+0.15H, cor (0.04,0.055,0.085), rough 1.0, a 1600..3300 m.
CONE NAO: os primeiros 10 cones leram-se como PIRAMIDES (amador); esfera enterrada = morro arredondado.

ARMADILHAS DE PROCESSO:
- `unreal.get_editor_subsystem(StaticMeshEditorSubsystem)` devolve None em `-run=PythonScript`: o SM_MeioFio
  reimportado pelo criar_passeio.py perdeu o Nanite -> correr `ligar_nanite_malha.py` (seta `nanite_settings.enabled`).
- tool_executar_processo com o .bat deu "arquivo em uso": rodar o .bat/UnrealEditor-Cmd por subprocess no tool_executar_python.
- O editor so deixa UM play por sessao: cada iteracao = parar -> fechar janela -> build (Saved/build_sb.bat ~20 s) -> abrir -> play.
- `FLinearColor`/`FColor` de `SetVolumetricFogAlbedo` e FColor (0-255), nao FLinearColor.

## LUZ DO POR-DO-SOL: A CAUSA DO "TUDO LARANJA" (medido 2026-12-24 22:46) — REVERTIDA 22:53

> O estado BOM e o commit Teste `fa5881d`. A rodada de luz (5be6bcb, a476a1f: contraste quente/frio, morros de
> esfera, vale, specular baixo) foi REJEITADA pelo utilizador e revertida com `git reset --hard fa5881d` +
> `Saved/nuvens_ajustes.txt` reposto aos valores de antes. O que fica desta seccao:
> (1) a lista de valores quentes que o `ceu_sunset.py` deixou no mapa (ColorGain 1.30/0.84/0.55 etc.) - serve
> para diagnosticar "tudo laranja" noutra cena; (2) a licao: medir a CAUSA (qual valor quente esta no nivel)
> antes de mexer em 15 parametros de uma vez; (3) nunca inventar geometria de horizonte por conta propria.

Sintoma: a cena ficava laranja/marrom mesmo com o sol a 20-35 graus e o pos-processo neutro.
O `ceu_sunset.py` (que criou o mapa CeuSunset) deixou valores quentes nos ATORES que o AjustarNuvens
NAO reescrevia. Sao eles (e e isto que tem de ser zerado em runtime):

| onde | propriedade (valor que estava) | setter no C++ (SkateWorldBuilder::AjustarNuvens) |
|---|---|---|
| PostProcess do nivel | `ColorGain = (1.30, 0.84, 0.55)` (prioridade 10 vencia o volume do builder) | `S.bOverride_ColorGain=true; S.ColorGain=FVector4(1,1,1,1)` |
| DirectionalLight | `AtmosphereSunDiskColorScale = (12.0, 4.5, 1.2)` | `SetAtmosphereSunDiskColorScale(FLinearColor(1,1,1,1))` + `SetAtmosphereSunLight(true)` + `SetLightSourceAngle(1.0)` + `SetBloomTint(FColor(255,255,255))` |
| SkyAtmosphere | `SkyAndAerialPerspectiveLuminanceFactor = (1.0, 0.66, 0.40)` | `SetSkyAndAerialPerspectiveLuminanceFactor(FLinearColor(AtmLuzR,AtmLuzG,AtmLuzB,1))` + `SetMieAnisotropy(0.8)` |
| SkyLight | `LowerHemisphereColor = (0.16, 0.09, 0.075)` | `SetLowerHemisphereColor(FLinearColor(0.10,0.10,0.12))` |
| ExponentialHeightFog | `DirectionalInscatteringLuminance = (1.0, 0.48, 0.18)` | `SetDirectionalInscatteringColor(FLinearColor(cor da neblina))` |

Depois disso: ceu azul-acinzentado no topo (medido 79,99,109), branco-quente no lado do sol (193,183,162),
nuvens brancas, asfalto iluminado quente (145,118,75). Antes: 110,67,33 / 211,135,63 (tudo laranja).
LICAO: antes de "afinar parametros a esmo" (sol, WhiteTemp, ColorGainShadows), procurar valores que outro
script deixou nos atores do nivel (PostProcess, SkyAtmosphere, DirectionalLight, Fog) e REESCREVE-LOS.

## HORIZONTE SEM BURACO (2026-12-24)

- Os 14 "morros" de esfera foram REMOVIDOS (pedido do utilizador: pareciam bolhas gigantes).
  `ConstruirHorizonte()` agora so corre com `horizonte=1` no skate_ajustes.txt (default 0 = desligado).
- Sem morros, o ceu mostrava o hemisferio inferior da atmosfera (faixa lilas entre o chao e o horizonte).
  Cura no fim de `ConstruirRua()`:
  1. plano inclinado 9000 m com a mesma `InclinacaoDaRua()` (a encosta da rua);
  2. plano HORIZONTAL 60 km em z = AlturaEm(ComprimentoDaRua) - 0.2 (o vale no fim da rua, fecha a faixa).
- A faixa lilas tambem vinha da neblina com cor fria (0.16,0.24,0.38) -> agora (0.50,0.52,0.58).

## NUVENS: `mid=0` = os parametros de nuvem NAO sao aplicados

No AjustarNuvens(), sem `mid=1` o material do VolumetricCloud nao e trocado (so altitude); `cobertura`,
`densidade` etc. ficam ignorados. (ver nuvens_ajustes.txt: `mid=0`.)


## CARRO REAL (Ferrari 458) — modelo GLB -> UE, materiais por script, rodas/porta no C++ (2026-12-24)

- FONTES (sem login, CC): three.js `examples/models/gltf/ferrari.glb` (Ferrari 458 Italia, 358k tris, 17
  materiais SEM texturas — so cores/metallic/rough) e Khronos `glTF-Sample-Assets/Models/CarConcept/glTF-Binary/CarConcept.glb`
  (carro-concept, 213k tris, 29 materiais com 15 texturas, portas/hood/wheels em hierarquias separadas, CC BY 4.0).
  Baixados com tool_baixar_arquivo direto do raw.githubusercontent.com.
- ESTRUTURA do ferrari.glb (Blender, import gltf): frente = +Y, chao z=0, ~4.53 m de comprimento, 51 malhas;
  vazios-pai: main (corpo+interior), wheel_rr/rl/fl/fr (cada roda = wheel+rim+tire+brake+centre+nuts) e
  steering_wheel (7 pecas). O objeto "body" tem 346 ilhas (cada peca duplicada = concha dupla). As PORTAS sao
  ilhas do proprio `body`: centro |x| > 0.7 m, y em -0.75..1.0, z em 0.15..1.05, >=250 verts (820 inclui a
  concha + 326 do espelho). Separar com bmesh: nova malha so com as faces cujos verts estao nessas ilhas, e
  apagar do `body` as faces das ilhas das portas. Script: `gerados/unreal/scripts/ferrari_preparar.py`.
- TRANSFORM para o UE: rotacao -90 em Z no espaco Blender (frente +Y -> +X); NAO escalar (deixar metros — o
  FBX do Blender ja multiplica por 100 e o UE recebe cm certos: 226.7 de meia-extensao X). Exportar cada peca com
  `bpy.ops.export_scene.fbx(use_selection=True, object_types={'MESH'}, bake_space_transform=True, mesh_smooth_type='FACE')`.
- IMPORT no UE (UnrealEditor-Cmd -run=PythonScript com FbxImportUI "legacy": `Interchange.FeatureFlags.Import.FBX 0`
  + mesh_type_to_import=FBXIT_STATIC_MESH): o UE MESCLA a translacao do no na geometria — todas as 5 malhas
  ficam com origem em (0,0,0) do carro (car-space) e o eixo Y fica ESPELHADO (Blender +Y -> UE -Y; o motorista
  do ferrari fica em -Y). Consequencia: para rodar a porta/roda em volta de um ponto, nao ha pivo — calcular
  `L = C + qθ·Alvo − qθ·qExtra·PivoMalha; Q = qθ·qExtra` (PosicionarCarro em SkaterPawn.cpp).
- ESPELHAMENTO: sentido do yaw para a porta do lado -Y ABRIR = yaw POSITIVO (rota X->Y no UE: o bico da porta
  vai para -Y). Dobradica do ferrari (UE): (72.66, -91.01, 52.47); centro do volante (34.57,-34.6,79.89);
  rodas: FL(115.53,-84.26) FR(115.45,82.87) RL(-149.50,-82.13) RR(-149.63,82.44), raio 35.8; malha da roda
  usada = a do wheel_rr, em (-149.63, 82.44, 35.8).
- MATERIAIS: criar por script (MaterialEditingLibrary: Constant3Vector -> MP_BASE_COLOR, Constant -> MP_METALLIC /
  MP_ROUGHNESS / MP_OPACITY / MP_EMISSIVE_COLOR / MP_SPECULAR) e atribuir por nome de slot:
  `sm.get_editor_property('static_materials')` da os `material_slot_name` (nomes do glTF: Body_Color,
  metal_chrome, Tires, Glass_Gray, Leather_red, ...); `sm.set_material(i, asset)` funciona e o save grava;
  confirmar lendo de volta `material_interface.get_name()`.
- ARMADILHA UE PYTHON: `unreal.MaterialProperty` NAO tem MP_CUSTOMDATA*/MP_CUSTOM_DATA* (o clearcoat fica para
  a UI); a lista completa foi lida: MP_AMBIENT_OCCLUSION..MP_WORLD_POSITION_OFFSET (sem custom data).
- TETO/AUTO-ENCAIXE: `CarroCorpo->Bounds` topo = 123.6 cm do Ferrari -> TetoRel; o dz do assento = TetoRel − 5
  − 23.5 − carro_cabeca_fim(115.8) − 8.5 = −29.2 cm (cabe a 5 cm do teto; sentado: Hips (local -4,-38,+30),
  maos a ~13 cm do volante, medido por telemetria).
- DESTRUICAO (`carro_bater=1` forca; ou trace a frente com vel > 3 m/s): pega a posicao/rotacao atuais de
  rodas/portas/volante e integra restos com gravidade manual (v z −980, ressalto 0.32, atrito 0.72 no resto);
  o corpo fica com roll 6.5 e −5 cm. Tudo no PosicionarCarro (sem fisica do Chaos, sem colisao nas malhas).
- Build manual: `Saved/build_ambos.bat` (cl @SkaterPawn.cpp.obj.rsp + link) = 30 s com o editor fechado.

## MAPA DE TERCEIROS (Demo_Environment do Downtown West) NO PIE: O GAMEMODE GLOBAL CONSTRUIA A NOSSA CENA POR CIMA (2026-12-26)

- SINTOMA: o viewport do editor mostrava a cidade bonita (praça de tijolo, Corner Cafe, céu com nuvens), mas ao dar Play ficava escuro, chão estourado de branco, céu preto e com o aviso vermelho `TEXTURE STREAMING POOL OVER 426.031 MiB BUDGET`.
- CAUSA (medida no LogTemp do PIE): `ASkateGameMode::BeginPlay` (GlobalDefaultGameMode no DefaultEngine.ini) fazia
  `Mundo->SpawnActor<ASkateWorldBuilder>` em QUALQUER mapa. O builder construiu a nossa rua antiga (580 objetos,
  `[ASFALTO]`, `[PASSEIO]`, `[MEIOFIO] 640`) e `AjustarNuvens()` SOBRESCREVEU a luz do mapa: sol `pitch=-4`, 6000 cd,
  neblina, atmosfera e exposição/ColorGain do nosso CeuSunset (`[CEU] sol: pitch=-4.0 ...`, `[CEU] pos: exposicao=-1.95`).
  NA MESMA RODADA o pawn ia para `SetActorLocation(PontoDePartida)` (200,0,75) e criava `LuzDoSkatista` (40000 cd, raio 700)
  = uma bola branca de luz em cima do tijolo. Nada disso era defeito do pack.
- CURA (três pontos, todos por nome de mapa): `GetWorld()->GetMapName().Contains(TEXT("CeuSunset"))` em
  (1) `SkateGameMode::BeginPlay` (não spawnar o builder), (2) `SkaterPawn::BeginPlay` (não teleportar para PontoDePartida),
  (3) `SkaterPawn::ConstruirPersonagem` (não criar a luz do skatista). Em PIE o nome vem com prefixo (`UEDPIE_0_Demo_Environment`):
  usar `Contains`, nunca `==`. O mapa do demo TEM PlayerStart próprio e as sub-levels `Daytime_Lighting`/`Nightime_Lighting`
  (a diurna carrega sozinha no PIE: SkySphere `SM_SkySphere` + `M_Image_Sky_Inst`, SkyLight, ExponentialHeightFog,
  PostProcessVolume; NÃO tem SkyAtmosphere — o céu é o sky sphere com textura).
- STREAMING: `[SystemSettings] r.Streaming.PoolSize=2500` no DefaultEngine.ini (o default dava orçamento de 426 MiB) →
  o aviso vermelho desaparece e as texturas 4K do pack mantêm nitidez.
- MAPA DE ARRANQUE: `GameDefaultMap` e `EditorStartupMap` = `/Game/Downtown_West/Maps/Demo_Environment` (abre já na cidade;
  o CeuSunset continua acessível e é o único onde o builder roda).
- BUILD LENTO: com o disco a ~4 MB/s (depois de copiar 11 GB), um `cl.exe` que levava 20 s passou a levar minutos.
  Correr o `.bat` em segundo plano e acompanhar com `tool_listar_processos(pid, esperar=120)` em vez de `aguardar` com teto curto.

## DEMO NO PIE: LIMITES DA RUA ANTIGA, CAMARA DE CIMA (TECLA 1) E QUALIDADE DE RENDER (2026-12-26)

- **LIMITE INVISIVEL A ~4,6 m**: o Tick do pawn aplicava SEMPRE os ferros da rua do CeuSunset —
  `|Y| > LarguraDoCorredor(460)`, `X > FimDaRua(31600)` (volta a `PontoDePartida` 200,0,75), `X < 0`,
  e `TempoSemChao > 0.6 s` -> `PontoDePartida`. No Demo isto e parede/teleporte no meio da cidade.
  Cura: gate `GetWorld()->GetMapName().Contains("CeuSunset")` nos tres; no Demo, o "sem chao" volta a
  `GUltimoPontoFirme` (ultimo ponto com trace de chao valido) e nao ao PontoDePartida.
- **ARMADILHA MEDIDA**: as copas das arvores do Demo TEM colisao; subir a uma deixa o ator a ~8 m, o trace de chao
  (de Z+120 até Z-400 = 520 cm) falha e dispara `[SKATE] sem chao`. Nao e defeito do mapa.
- **TECLA 1**: no CeuSunset 1-9/0 = `SaltarPara`; no Demo a tecla 1 alterna `GCameraDeCima`
  (log `[SKATE] camera de cima: SIM/nao`). Ajuste `cam_topo=1` no `skate_ajustes.txt` forca ligada (para foto).
- **CAMARA DE CIMA (o angulo da foto de referencia)**: `Diretor->DefinirCine(true, Pos, Olhar, Fov)` com
  Pos = ator - Frente*`cam_topo_dist`(220) + Lado*`cam_topo_lado`(0) + Z*`cam_topo_alt`(620);
  Olhar = ator + Z*`cam_topo_alvo_z`(55); FOV `cam_topo_fov`(55); `RigidezDoCine = cam_topo_rigidez`(3);
  `DefinirTempoDeBlend(cam_topo_blend=1.0)`. Usa o MESMO blend SmoothStep do director (ida e volta suaves);
  com `DefinirCine(false)` todos os quadros quando desligada. Medido no PIE: a foto bate com a referencia.
- **AJUSTE 2026-12-26 04:47 (pedido: mais recuada, mais alta, esticar ao andar, blend mais rapido)**:
  defaults agora `cam_topo_dist`=420 (era 220), `cam_topo_alt`=700 (era 620), `cam_topo_blend`=0.35 (era 1.0).
  O "esticar" com a velocidade: `GTopoVelocidade` = FInterpTo(VelocidadeAtual / `cam_topo_vel_ref`(6),
  `cam_topo_vel_suave`(2.5)); DistTopo += `cam_topo_dist_vel`(150)*GTopoVelocidade e
  AltTopo += `cam_topo_alt_vel`(50)*GTopoVelocidade (tudo em skate_ajustes.txt, lido ao vivo).
  Medido no PIE: parado dist=420/alt=700; a andar 1.97 m/s dist=535/alt=716.5 (49 cm de extra + o lag do
  VInterpTo com RigidezDoCine 3); para e volta a 420/700.
- **ARMADILHA**: chave duplicada no skate_ajustes.txt — o mapa usa a ULTIMA; ao acrescentar uma chave, procurar
  se ja existe (fez `pe_anda_teste=1` antes de `pe_anda_teste=0` e o valor ficou 0 sem aviso).
- **PORQUE JA HAVIA CAMARA DE CIMA POR BAIXO DE ARVORE**: `USkateCameraDirector::ChaoAbaixo` faz LineTrace para baixo
  no XY da camara; por baixo da copa o trace bate na folhagem (`tree_pine_a8_75`) e sobe a camara para
  `Chao.Z + DistanciaMinimaDoChao` -> ~645 cm acima do ator, suavizado pelo VInterp. Confirmado no log.
- **QUALIDADE DE RENDER (medida no DefaultEngine.ini)**: esta no preset de placa fraca de 2026-11-30 —
  `r.RayTracing=False` (GTX 1660 Ti Max-Q 6 GB, sem nucleos RT), `r.DynamicGlobalIlluminationMethod=0` (Lumen GI OFF),
  `r.ReflectionMethod=2` (SSR) e `r.SSR.Quality=0`, `r.Shadow.Virtual.Enable=0` + Shadow.MaxResolution 1024,
  `r.GenerateMeshDistanceFields=False` (sem isto nao ha Lumen por software), `r.ScreenPercentage=60`,
  `r.AntiAliasingMethod=2` (TAA), `r.SkyLight.RealTimeReflectionCapture=0`.
  ON: `r.VolumetricFog=1`, `r.VolumetricCloud=1`, `r.MotionBlurQuality=2`, `r.SkyAtmosphere=1`, SSAO por post-process.
  O visual vem da luz + PostProcessVolume do proprio Demo (`Daytime_Lighting`), nao de Lumen/RT.
  FPS medido pelo dt do log: 0.03-0.07 s -> ~15-33 fps.

## TESTE DE LUMEN (2026-12-26 04:55-05:02): 29 -> 3.7 fps, REVERTIDO

- Pedido: "tentar ligar Lumen + distance fields + ScreenPercentage 100; se ficar muito lento, volta".
- Mudado no `Config/DefaultEngine.ini` (RendererSettings): `r.Shadow.Virtual.Enable=1`,
  `r.GenerateMeshDistanceFields=True`, `r.DynamicGlobalIlluminationMethod=1`, `r.ReflectionMethod=1`;
  e `[SystemSettings]` `r.ScreenPercentage=100`. Conferido pelo MCP (SearchCVars) que pegou: GI=1, Refl=1, DF=1, SP=100, VSM=1.
- Custo no 1o arranque: rebuild de distance fields de dezenas de meshes (1-5 s cada, no log `LogMeshUtilities: Finished distance field build`);
  depois disso o PIE rodou a dt=0.33 s = **3 fps** (contra 0.034 s = 29 fps antes do teste).
- Efeito colateral medido: a GPU (GTX 1660 Ti Max-Q, 6 GB) ficou a **88 C e 1140 MHz (max 2100)** — thermal throttling:
  mesmo DEPOIS de reverter o ini, a sessao seguinte deu 11 fps ate arrefecer (depois subiu a 21 fps).
- Conclusao: nesta placa nao da — 3.7 fps. Ini REVERTIDO aos valores de antes (VSM=0, DF=False, GI=0, Refl=2, SP=60).
  Para "mais qualidade" sem morrer: subir so o `r.ScreenPercentage` (60->70/80) ou ligar so `r.SSR.Quality`, um de cada vez e medindo o dt.

## CAMARA DE CIMA: A TECLA 1 "NAO VOLTAVA" (2026-12-26 04:52-05:00) — CURADO

- SINTOMA: pressionar 1 ligava a camara de cima (cine) mas nao voltava a normal; a camara ficava em 420/700.
- CAUSA (provada por sonda): a condicao era `if (GCameraDeCima || Ajuste("cam_topo")>=0.5)` — o arquivo
  `skate_ajustes.txt` tinha `cam_topo=0` e o jogo tinha em cache `cam_topo=1`. O reload so compara `FDateTime`
  (GetTimeStamp); a edicao que pôs `cam_topo=0` caiu no MESMO timestamp da leitura -> nunca recarregou.
  PROVA: reescrever o ficheiro (novo mtime) fez logar `ajustes lidos: 233` e a camara voltou na hora (dist 300, alt 80).
- CURA (dupla):
  1. o `cam_topo` agora e so o estado INICIAL, aplicado UMA vez por pawn: `static TWeakObjectPtr<const ASkaterPawn> GPawnDoTopo;
     if (GPawnDoTopo.Get() != this) { GPawnDoTopo = this; GCameraDeCima = Ajuste("cam_topo",0)>=0.5; }` e o `if` usa so `GCameraDeCima`.
     (static bool simples NUNCA — o process do editor vive varias sessoes PIE e a inicializacao nao voltava a correr.)
  2. `Ajustes()` passou a comparar TAMBEM o tamanho do ficheiro: `const int64 Tamanho = IFileManager::Get().FileSize(*Caminho);
     if (Data != GDataDosAjustes || Tamanho != GTamanhoDosAjustes) {...}`.
- ESTICAR mais visivel (pedido: "um pouco mais alta, e ao andar afasta mais, tipo solavanco"): com `cam_topo_vel_ref=2.0`
  (a velocidade de andar e ~1.98 m/s -> normaliza para ~1), `cam_topo_dist_vel=260`, `cam_topo_alt_vel=90`.
  MEDIDO no PIE (a andar 1.97 m/s): dist=742 / alt=789 contra parado dist=420 / alt=700 (antes 535/716 era so +49 cm).
  O lag do VInterp (RigidezDoCine 3) soma ~66 cm a 2 m/s — e o "solavanco" que o utilizador via na camara de 3a pessoa.
- ARMADILHA do teste: ao por `cam_topo=1` no ajustes para uma foto, a tecla 1 continua a alternar; para o teste automatico
  usar `pe_modo_teste=1` + `pe_anda_teste=1` (IniciarDesmonte + Frente=1 => anda sozinho em Modo 2) — e APAGAR os tres no fim.

## MENU DE QUALIDADE NO JOGO (Esc/Tab) — SLATE EM C++ (2026-12-26 05:20-05:32)

- Pedido: "desfazer o Lumen (deixar o padrao que estava) e criar um menu quando apertar Esc com checkbox para ligar/desligar Lumen, Ray Tracing, VSM, Distance Fields, ScreenPercentage, SSR, sombras, TSR, motion blur".
- O ini JA estava no preset rapido (GI=0, ReflectionMethod=2, DF=False, VSM=0, ScreenPercentage=60, SSR=0), conferido pelo MCP SearchCVars (`r.DynamicGlobalIlluminationMethod` = 0).
  O menu APENAS alterna cvars em runtime (`GEngine->Exec`) — nao persiste; ao reiniciar o PIE/jogo volta ao ini (tudo desligado = padrao).
- ONDE VIVE (tudo em `SkaterPawn.cpp`, namespace anonimo — sem asset UMG): `class SSkateMenu : public SCompoundWidget`,
  `MostrarMenuQualidade(PC, bMostrar)`, globais `GMenuQualidade` (TSharedPtr<SWidget>) e `GMenuQualidadeAberto`;
  toggle em `ASkaterPawn::Entrada()`: `PC->WasInputKeyJustPressed(EKeys::Escape) || ...EKeys::Tab` -> MostrarMenuQualidade; aberto, `Entrada()` zera velocidades e retorna.
  Abrir: `GEngine->GameViewport->AddViewportWidgetContent(widget, 100)`; fechar: RemoveViewportWidgetContent.
  Cursor: `PC->bShowMouseCursor = true` + `FInputModeGameAndUI` com `SetWidgetToFocus(widget)`; fechar: `FInputModeGameOnly`.
  Layout: `SOverlay` (slot Fill = `SBorder` branco alpha 0.55 como dim; slot Center = `SBorder` escuro com `SBox.WidthOverride(620)` + `SVerticalBox`).
  Linha: `SHorizontalBox [ SCheckBox .IsFocusable(false) | STextBlock nome | STextBlock detalhe ]`.
  Estado: `IsChecked_Lambda` le `IConsoleManager::Get().FindConsoleVariable(Nome)->GetInt()`; `OnCheckStateChanged_Lambda` aplica `GEngine->Exec(nullptr, TEXT("cvar valor"))` e loga `[MENU] ...`.
- CVARS DO MENU: Lumen = `r.DynamicGlobalIlluminationMethod 1/0` + `r.ReflectionMethod 1/2`; Ray Tracing = `r.RayTracing 1/0` (exige reiniciar; placa sem nucleo RT);
  VSM = `r.Shadow.Virtual.Enable 1/0`; Distance Fields = `r.GenerateMeshDistanceFields 1/0` (so completo ao reiniciar);
  Resolucao = `r.ScreenPercentage 100/60`; SSR = `r.SSR.Quality 3/0`; Sombras = `r.Shadow.MaxResolution 4096/1024`;
  TSR = `r.AntiAliasingMethod 4/2`; Motion blur = `r.MotionBlurQuality 2/0`.
- ARMADILHA 1 (link): declarar `"Slate"` e `"SlateCore"` em `Teste.Build.cs` PublicDependencyModuleNames — sem isso COMPILA mas o link da 133 erros
  LNK2001/LNK2019 (SWidget::GetReadableLocation, SCheckBoxStyle::TypeName, LogSlate...). Depois de mudar o Build.cs: UBT completo
  (`Build.bat TesteEditor Win64 Development -project=... -waitmutex`): 100 s (UHT 32 s + link); o `build_pawn.bat` (cl + link) volta a servir depois.
- ARMADILHA 2 (fechar no PIE): com o menu aberto o Slate agarra o Tab (navegacao entre widgets) e a tecla nao chega ao pawn;
  o Esc do PIE e o atalho global "Stop" do editor (`UI_COMMAND(StopPlaySession, "Stop", ..., EKeys::Escape)` em DebuggerCommands.cpp) — Esc sozinho PARA o PIE.
  Cura: no SSkateMenu, `SupportsKeyboardFocus()=true` + `OnKeyDown` (Esc/Tab => Fechar + FReply::Handled) e `ModoDeEntrada.SetWidgetToFocus(GMenuQualidade)`
  (mais `.IsFocusable(false)` nos SCheckBox para o clique nao roubar o foco do menu).
  No PIE, **Shift+Esc** chega ao jogo como Esc sem parar o PIE (forums.unrealengine.com/t/how-to-disable-esc-key-in-pie-mode/43049) — PROVADO: abre e fecha (log `[MENU] qualidade: ABERTO`/`fechado`).
  Para Esc "puro" no PIE: Editor Preferences > Keyboard Shortcuts > remover/mudar o Stop (Esc -> Shift+Esc). Num jogo empacotado o Esc e livre.
- PROVA (PIE): clique em "Resolucao 100%" -> log `[MENU] r.ScreenPercentage 100` e SearchCVars confirmou 100; clicar de novo -> 60. Print do menu: `.axio/prints/print_20261226_052753.png`.
- ARMADILHA 3: o editor demora/ficha a fechar a janela (processo vivo 20+ s depois da janela sumir) — esperar e, se nao sair, `psutil.Process(pid).kill()`;
  senao o link falha com LNK1104 (DLL preso).

## MENU DE QUALIDADE: TAB + CVARS READ-ONLY GRAVAM NO INI DO PROJETO (2026-12-26 05:53)

- **TECLA**: o Esc do PIE e o atalho "Stop" do editor (para a simulacao) — o menu fica em **Tab** (`OnKeyDown` do
  `SSkateMenu` e `WasInputKeyJustPressed(EKeys::Tab)` no `Entrada`); Esc nao e capturado pelo menu.
- **CVARS READ-ONLY** (`Error: r.X is read only!`): `r.RayTracing` e `r.GenerateMeshDistanceFields` sao ECVF_ReadOnly —
  `GEngine->Exec` nao os muda e a checkbox nunca marca (o estado era lido do cvar). Cura: gravar no INI do projeto
  (`[/Script/Engine.RendererSettings]`, `r.RayTracing=True|False`) e o rotulo avisar "aplica ao reiniciar"; a checkbox le o INI.
- **ARMADILHA DO INI**: `GConfig->SetBool(Sec, Chave, Valor, GEngineIni)` + `Flush(false, GEngineIni)` NAO escreveu no
  `Config/DefaultEngine.ini` do projeto (mtime ficou no antigo e nada apareceu em `Saved/Config`) — no editor o GEngineIni
  nao e esse ficheiro. Cura que funcionou: ler/gravar DIRETO com `FFileHelper::LoadFileToStringArray`/`SaveStringArrayToFile`
  em `FPaths::ProjectConfigDir() / "DefaultEngine.ini"` (achar a secao, trocar a linha `chave=Valor`, ou inserir no fim dela).
  O ficheiro e ASCII/CRLF (sem BOM) — o Load/Save preserva.
- **PROVA (PIE)**: clique em Ray Tracing -> log `[MENU] r.RayTracing=True gravado em DefaultEngine.ini (aplica ao reiniciar)`,
  ficheiro mudou (mtime + linha) e a caixa marcou; Distance Fields idem; clicar de novo -> `False` e ini igual ao original.
- **COMO CLICAR NA CAIXA**: o `SCheckBox` tem ~12 px — clicar ao lado (no texto) nao marca; medir pelo print de regiao
  (`janela:x,y`) e clicar no centro da caixinha (ex.: janela:438,350 para o Ray Tracing na janela 1286x760).
