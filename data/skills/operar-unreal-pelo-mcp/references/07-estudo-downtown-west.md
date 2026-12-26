# Estudo do Downtown West Modular Pack (Demo_Environment) — medido 2026-12-26

O pacote (Fab, grátis, PurePolygons) está em `D:\Programas\UE4\PROJETOS\Teste\Content\Downtown_West`
(1252 ficheiros / 11,8 GB) e a origem em `...\FabLibrary\Downtown West Modular Pack-0faf8b5d`.
O mapa é o `Maps\Demo_Environment.umap` com sub-levels `Sub-Levels\Daytime_Lighting.umap`,
`Nightime_Lighting` e `FX_Environment`. É a cena que aparece nas imagens da Fab.

Os relatórios dos agentes (inventário de materiais/texturas, assets, uso e Fab) ficam em
`gerados/unreal/estudo_downtown/01_materiais.md` … `04_fab_e_packs.md`.

## Luz, céu e pós-processo do Demo (VALORES MEDIDOS por MCP `get_properties`, no PIE, 2026-12-26)

### DirectionalLight_1 (LightComponent0)
- RelativeRotation: pitch −23.0°, yaw −11.6°, roll 8.1°
- Intensity 3 · LightColor (1.0, 0.922, 0.710) · bUseTemperature false (Temperature 6500)
- IndirectLightingIntensity 1 · VolumetricScatteringIntensity 2.5
- SpecularScale 1 · DiffuseScale 1 · LightSourceAngle 0.5 · LightSourceSoftAngle 0
- bAtmosphereSunLight true · AtmosphereSunLightIndex 0
- CastShadows true · DynamicShadowDistanceMovableLight 20000 · DynamicShadowCascades 7 ·
  CascadeDistributionExponent 2 · ShadowAmount 1 · bCastVolumetricShadow true

### SkyLight_4 (SkyLightComponent0)
- Intensity 3 · LightColor **(0.878, 0.933, 1.0)** (tinta azulada)
- bRealTimeCapture false · SourceType SLS_CapturedScene
- LowerHemisphereColor (0,0,0) · bLowerHemisphereIsBlack true · SkyDistanceThreshold 150000
- VolumetricScatteringIntensity 1 · IndirectLightingIntensity 1

### ExponentialHeightFog_1 (HeightFogComponent0)
- FogDensity 0.006 · FogHeightFalloff 0.5 · FogMaxOpacity 0.15 · StartDistance 500 · FogCutoffDistance 0
- FogInscatteringLuminance **(0.594, 0.843, 1.0)** (azul frio)
- DirectionalInscatteringLuminance (0.25, 0.25, 0.125) · Exponent 4 · StartDistance 10000
- bEnableVolumetricFog true · ScatteringDistribution 0.98 · VolumetricFogAlbedo (1, 0.988, 0.969)
  · ExtinctionScale 2 · Distance 10000 · SkyAtmosphereAmbientContributionColorScale (1,1,1)
- bOverrideLightColorsWithFogInscatteringColors false

### PostProcessVolume_2 (bUnbound true, Priority 0, BlendWeight 1)
Overrides ativos: WhiteTemp, ColorSaturation, ColorContrast, ColorGamma, SceneFringeIntensity,
BloomMethod, BloomIntensity, AutoExposureMinBrightness, AutoExposureMaxBrightness,
AmbientOcclusionIntensity, AmbientOcclusionRadius, MotionBlurAmount, RayTracingGI,
TranslucencyType, VignetteIntensity.

- Temperatura: WhiteTemp 6000 (TEMP_WhiteBalance)
- ColorSaturation 1.024 · ColorContrast 1.029 · ColorGamma 1.009 (todos os canais); ColorGain 1;
  ColorOffset 0; sombras/mid/highlights todas neutras (1.0)
- SceneFringeIntensity 0.059
- Bloom: BM_SOG · BloomIntensity 0.75 · GaussianIntensity 1 · SizeScale 4 · sizes 0.3/1/2/10/30/64 ·
  tints cinzentos (0.346/0.137/0.117/0.065/0.065/0.061) · Threshold −1
- Tonemapping: Filmic · FilmSlope 0.879 · FilmToe 0.55 · FilmBlackClip 0 · FilmWhiteClip 0.039
- AutoExposure: AEM_Histogram · Bias 1 · **MinBrightness 0.5 · MaxBrightness 1** (faixa estreita =
  exposição quase travada) · SpeedUp 3 · SpeedDown 1 · physical camera exposure true
- VignetteIntensity 0.6 · MotionBlurAmount 0.5 (max 5) · AO Intensity 1 / Radius 250
- TranslucencyType Raster · LensFlareIntensity 1 · FilmGrain 0 · DoF Fstop 4 (min 1.2)

### Outros atores do sub-level
- **Céu = StaticMeshActor `SM_SkySphere_9`** (esfera de céu com material de imagem — não há ator
  SkyAtmosphere nem VolumetricCloud: `find_actors` por essas classes devolveu 0).
- `SpotLight_1` e dezenas de `lamps_tree_light*` (luzes dos postes/árvores).
- ~6 `SphereReflectionCapture*` + `BoxReflectionCapture*` (reflexos locais capturados no mapa).

## Receita para replicar noutro mapa (nesta ordem)
1. Céu: esfera de céu com material de imagem (pack: `Materials/Sky/M_Image_Sky`) ou SkyAtmosphere
   (aí bAtmosphereSunLight=true no sol).
2. Sol: pitch ≈ −23°, yaw ≈ −12°; 3 lux; cor (1, .92, .71); LightSourceAngle 0.5;
   VolumetricScattering 2.5; cascatas 7 / 20000 / exp 2; CastVolumetricShadow.
3. SkyLight: Intensity 3, tinta azul (0.88, 0.93, 1.0), CapturedScene, hemisfério inferior preto.
4. Neblina: Density 0.006, Falloff 0.5, MaxOpacity 0.15, Start 500; inscattering azul fria
   (0.59, 0.84, 1.0); directional (0.25,0.25,0.125) exp 4; volumetric fog ON (albedo quente,
   extinction 2, distribuição 0.98).
5. PostProcess unbound: WhiteTemp 6000; sat 1.024 / contraste 1.029 / gamma 1.009; bloom 0.75
   (SOG, 6 camadas); Film 0.879/0.55/0/0.039; exposição Histogram bias 1 com min 0.5 e max 1
   (trava); vignette 0.6; motion blur 0.5/5; AO 1/250; fringe 0.059.
6. Reflection captures (Sphere/Box) espalhados para os reflexos locais no chão e vitrines.

## Armadilhas medidas
- **MCP ProgrammaticToolset**: o script corre em sandbox com `json, math, re, copy, time, datetime`
  — `any()`/`all()`/`sum()` NÃO existem (deram `name 'any' is not defined`).
- `get_properties` falha a chamada INTEIRA se um dos nomes pedidos for inválido (ex.: `Rotation`
  no SkyLightComponent) → pedir em blocos pequenos, nomes só dos existentes.
- Cada chamada MCP devolve junto as linhas NOVAS do log do Unreal: com a telemetria do skate ligada
  (~4 linhas/2 s) a resposta trunca o RESULTADO — devolver dicionários PEQUENOS do script.
- `get_properties` devolve os valores de `settings` (PostProcessSettings) com as chaves em
  minúscula na primeira letra (ex.: `whiteTemp`, `bloomIntensity`) e bOverride_* com maiúscula.
- Estes valores são do sub-level carregado em PIE (`UEDPIE_0_Daytime_Lighting`); o mesmo conteúdo vale
  no editor com o mapa aberto.

## Fab (como se baixou e o que saber)
- Launcher Epic já logado nesta máquina; **biblioteca do Fab em `D:\Programas\UE4\PROJETOS\FabLibrary`**
  (Fab > engrenagem > aba Baixar; a chave "Local de instalação de jogos" não decide isto).
- "Adicionar ao projeto" às vezes para a meio → copiar com `robocopy /MT:16` (já liberado no Axio)
  e pôr a pasta no `.gitignore`.
- City Sample completo: requisitos 12 núcleos / 64 GB / 8 GB VRAM — não roda nesta máquina (6 GB).
  City Sample Crowd = só figurantes (12 MetaHumans + 123 anims). City Sample Buildings = módulos.
- Packs grátis com link e comparação: `gerados/unreal/estudo_downtown/04_fab_e_packs.md`. PurePolygons
  (autor do Downtown West) passou a Sierra Division; o pack é "Permanent Collection" (grátis para sempre).
  O FabToolset é um toolset dentro do MCP oficial do editor (não um MCP separado) e projetos
  `complete_project` (City Sample) só instalam pelo launcher. A Fab não publica tamanho (o campo
  `fileSizesRange` vem `null`): medir no disco depois de baixar.

## Materiais, texturas e decals (lido dos .uasset — relatório 01)

- **11 mestres**. `M_Ground_Master` (+`Tessellated`) e `M_Buildings_Master` (UV world-space +
  projeção top-down): **2 texture sets + blend por ruído world-space** (`T_blend_noise_a/b`,
  HeightLerp) = anti-tiling; **vertex paint R = blend dos sets, G = detail, B = poças**
  (`Add_Puddles_Vertex_Blue`, `Puddle_Roughness`); tessellation por height map. `M_Default_Master`:
  1 texture set com `Use_ORM` (R=AO, G=Roughness, B=Metallic) — é o pai de 42 das 71 MIs de
  `Buildings_Shared`. `M_Decals_Master` (`MD_DeferredDecal`, `DBM_DBuffer_ColorNormalRoughness`,
  opacidade simples ou **split R/G/B**). `M_Glass_Master` (Translucent + distortion). `M_Foliage_Master` /
  `master_foliage_cards` (`MSM_TwoSidedFoliage`, Masked, WPO de vento via `MF_Wind_Default` +
  `MPC_Global_Wind`, ~20 parâmetros `Wind_*`). `M_Image_Sky` (Unlit). `M_Empty` (Unlit).
- **Texturas: 549 (10,7 GB)** — 236 de 4096², 1 de 8192² (`T_decals_dripping_c`), 28 de 2048²;
  normais BC5 (56/56), albedo DXT1, máscaras DXT5; 220/278 em `TEXTUREGROUP_World`.
  As **4K/8K são o peso**: antes de copiar para o projeto, saber que o pack é 70% textura.
- **Decals: 18 MIs** (`MI_Decal_Cracks`, `_Grunge_a/b/b_dark/c`, `_Drips_A/B`, `_RoadLines` (+Solid/
  Yellow/Blue), `_Road_Crosswalk` (+Half_A/B)) + 26 texturas (692,8 MB, ex.: `T_decal_road_line_*`
  4096×512, `T_decal_crosswalk_*` 4096×2048, `T_grunge_decal_a_normal` 110 MB).
- Limite honesto: o grafo do material NÃO é legível num `.uasset` — o que se sabe vem dos nomes de
  parâmetros, funções e comentários gravados. Para "copiar um efeito", abrir no editor ou usar a MI.

## Arquitetura da luz: por que o demo é controlado e barato (relatório 02)

- **A luz não está no mapa principal.** `Demo_Environment.umap` tem 6028 StaticMeshActor, 366
  DecalActor, 30 CineCameraActor e **zero** luz/sky/fog/post/reflection capture.
- A atmosfera é um **preset fechado em sub-level**: `Sub-Levels/Daytime_Lighting.umap` (1 sol + 1
  SkyLight + 1 fog + 1 PostProcessVolume + o SM_SkySphere + 29 SphereReflectionCapture + 2 Box) e
  `Nightime_Lighting.umap` (112 PointLight + 92 SpotLight, sem sol; bloom 2.0, vignette 0.35).
  `Night_Lighting` (0,01 MB) é um resíduo com 1 luz, e `FX_Environment` só tem a água da fonte.
  Trocar dia↔noite = trocar de preset, não de mapa.
- **O céu é um domo de imagem**: `/Engine/EngineSky/SM_SkySphere` scale 100, material `M_Image_Sky_Inst`
  (Unlit, panorama `T_Sky_Non_HDRI` 2048², parâmetros HDR Multiply/Power etc.). **Não há
  SkyAtmosphere nem VolumetricCloud em nenhum ficheiro do pacote** — a atmosfera que dá aquele
  visual é a pintura acesa + o sol quente, não física.
- Não usa ColorGain/LUT/Threshold: o contraste quente/frio vem de **sol (255,235,181) × skylight
  azul (224,238,255) × neblina azul (0,594; 0,843; 1,0) × exposição travada (min 0,5 / max 1)**.

## Assets e como montar uma rua com eles (relatório 03)

- **341 StaticMesh**: `building_a` 33 (café), `building_b` 46 (lojas/storefront, o mais completo),
  `building_d` 10, `building_e` 7, `building_f` 9, `awnings` 28, `bricks_large` 10,
  `ground_walkways` 33, `ground` 19, `props` 124, `foliage` 36 (+ 24 `FT_*`), `playground` 3,
  `background_mountain` 1. **Não existe `building_c`**.
- **Grelha de 50 cm**; pitches de 2 / 2,5 / 3 / 3,5 / 4 / 4,5 / 5 / 6 / 8 m no próprio nome; pisos de
  500 cm. Ex.: `SM_build_cafe_a_brick_2m` 26×200×20, `SM_ground_mod_curb_a` 100×500×19 (topo a 19 cm),
  `walk_tile_a_4m` 402×402, `awning_5m` 500×212×194, `mod_wall_b` 600×…×500, `seamBgone_a..e`
  (7–35 cm) para tapar juntas.
- **O comprimento NÃO está no mesmo eixo entre famílias** (building_a e top_trim em X; fiadas de
  tijolo, curb e building_f em Y; trims verticais e toldos em Z) → o script tem de ler os bounds e
  rodar as peças, nunca usar offset fixo.
- Roteiro medido: asfalto → lancil 5 m → calçada 5 m → piso 0 de lojas a 500 cm, pilares nas juntas
  e 1 porta a cada 3–4 módulos → cornija Z≈300 → piso 2 → piso 3 → `top_trim` + esquinas →
  `seamBgone` nas juntas → toldos 5 m → placas/posters/esplanada → postes a 10–15 m, hidrante,
  tampas → foliage (árvores 8–10 m, cards à distância + `SM_background_mountains`) → decals.
- Para as distâncias reais do autor: ler posições do `Demo_Environment` (6028 atores já colocados);
  ~110 peças têm o bulk data comprimido e só se medem no editor.
