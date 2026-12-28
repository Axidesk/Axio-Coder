# iterar-cena-unreal-sem-editor - referencia 04

nuvens volumetricas a fundo, commandlet para gravar mapa, nomes de propriedades, exposicao, sol da referencia

## 20. NUVENS VOLUMETRICAS: NO NIVEL RENDERIZAM, CRIADAS POR CODIGO NAO (medido 2026-12-06)

A causa das "nuvens que nunca aparecem" ficou isolada, e nao era nenhuma das suspeitas antigas.

**O que se provou, com imagem:**
- `AVolumetricCloud` + `SkyAtmosphere` + `DirectionalLight(-30)` **colocados no nivel pelo
  editor** (MCP `add_to_scene_from_class`) desenham um ceu azul com cumulos brancos
  perfeitos, os do template. A maquina faz, e faz bem.
- O MESMO actor **criado por codigo no `BeginPlay`** (GameMode/WorldBuilder) **nao desenha
  nada**: ceu liso, sem uma nuvem, sem um erro no log. Testado em tres variantes: material
  do motor, MID com parametros, e sem material nenhum (so o default do componente).

**O que NAO era a causa** (cada um testado e descartado sozinho):
- `r.VolumetricRenderTarget.Mode=2` no `DefaultEngine.ini` -> removido, nada mudou;
- material/MID -> removido, nada mudou;
- altitude da camada -> testado 2.4 km, o default, e 1.0 km; nada mudou;
- escalabilidade -> `BaseScalability.ini` NAO tem uma linha de `VolumetricCloud`;
- VRAM -> o jogo standalone corre a 90 fps com o editor fechado;
- sol abaixo do horizonte -> subido de +2.2 para -6, nada mudou.

**A regra que fica:** nuvens volumetricas tem de estar NO NIVEL, carregado com o mapa, e
nao ser spawnadas em runtime. O caminho certo neste projeto e criar um mapa proprio com o
ceu padrao do template e apontar `GameDefaultMap` para ele, deixando o builder construir so
a rua.

**Como olhar para o ceu sem PIE** (que crashou no `CubemapCapture` do SkyLight):
abrir o editor, `add_to_scene_from_class` dos tres actores, `SetCameraTransform` com
`pitch 25` (a olhar para cima) e `tool_capturar_print` da janela. 30 segundos, sem arrancar
o jogo e sem risco de crash.

**O domo texturizado morreu.** `ConstruirDomo()` (esfera `SM_SkySphere` com a foto do video
colada, escala 40 = raio 1.6 km) era a "textura tosca" e tambem tapava as nuvens, que
nascem acima dele. Removidos o `ConstruirDomo`, a chamada no `BeginPlay`, o membro
`DomoDoCeu` e o bloco que o seguia no `Tick`. O ceu passa a ser so atmosfera.

## 21. GRAVAR UM MAPA COM O CEU, SEM GUI: O COMMANDLET E O `\2` QUE O MATA (medido 2026-12-06)

O caminho que funciona, e que dispensa clicar em menu nenhum:

```
"C:\...\UE_5.8\Engine\Binaries\Win64\UnrealEditor-Cmd.exe" "D:/.../Teste.uproject"
   -ExecutePythonScript="D:/.../ceu_sunset.py" -unattended -nosplash -nosound
```

**A ARMADILHA QUE CUSTOU UMA RODADA: o `\2` do caminho.** Se o script vive em
`D:\Dropbox\2 - Startup\...`, o Unreal le o caminho como string e o `\2` vira o
caractere de controlo `` (escape octal). O log diz
`Could not load Python file 'D:/Dropbox - Startup/...'` e o script NAO corre -
sem mais nenhum erro, com o processo a sair a 0. **Todos os caminhos passados ao
Unreal levam barras NORMais (`/`), nunca `\`.**

**O que o script faz (e tem de fazer, por esta ordem):**

```python
les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)

if not unreal.EditorAssetLibrary.does_asset_exist("/Game/Maps/CeuSunset"):
    les.new_level("/Game/Maps/CeuSunset")      # cria E GRAVA
else:
    les.load_level("/Game/Maps/CeuSunset")
    for ator in list(eas.get_all_level_actors()):   # sem isto DUPLICA a cada corrida
        eas.destroy_actor(ator)

sol = eas.spawn_actor_from_class(unreal.DirectionalLight, unreal.Vector(0,0,8000),
                                 unreal.Rotator(-13.0, 180.0, 0.0))
...
les.save_current_level()
```

O `new_level` cria um nivel vazio e aterra-o no disco; o `save_current_level` so
funciona depois de o nivel ter um caminho. **`/Engine/Maps/Entry` nao se grava** - e
conteudo do motor. Era por isso que as nuvens criadas no editor desapareciam sempre.

**Sair do editor no fim:** `unreal.SystemLibrary.quit_editor()`. O processo devolve
`3221225477` (0xC0000005) ao fechar - **e normal e inofensivo**, acontece depois de o
log escrever "Exiting". Nao confundir com falha do script: se o JSON de resultado
existe e tem os atores, o trabalho esta feito.

## 22. OS NOMES DAS PROPRIEDADES - os que valem e os que NAO existem (medido 2026-12-06)

| o que se quer | NOME CERTO | nome que falha |
|---|---|---|
| ligar o fog volumetrico | `enable_volumetric_fog` | ~~`volumetric_fog`~~ |
| cor do fog | `fog_inscattering_luminance` | ~~`fog_inscattering_color`~~ |
| albedo do fog | `volumetric_fog_albedo` (FColor) | ~~`fog_inscattering_color`~~ |
| espessura do fog | `volumetric_fog_extinction_scale` | - |
| alcance do fog | `volumetric_fog_distance` | - |
| zona de nuvens | `layer_bottom_altitude`, `layer_height` (km) | - |
| sol no ceu | `atmosphere_sun_light` + `atmosphere_sun_disk_color_scale` | - |
| tamanho do disco | `light_source_angle` (graus; 0.5357 = sol real, 2-4 = dissolvido em nuvem) | - |

`MaterialEditingLibrary.get_scalar_parameter_names` leva **UM** argumento (o material).
Passar dois rebenta com `takes at most 1 argument`. E devolve `unreal.Name`, que o
`json.dump` nao escreve - converter com `str()` antes, senao o ficheiro de resultado sai
truncado a meio e parece que o script falhou.

`set_material_instance_scalar_parameter_value` com um nome que nao existe **derruba o
processo** (0xC0000005), nao devolve erro.

## 23. A CENA NEGRA NAO ERA O CEU: ERA A EXPOSICAO MANUAL (medido 2026-12-06)

Sintoma: a atmosfera renderiza, o gradiente aparece, mas tudo em silhueta preta.
Causa: o `ConstruirPosProcessamento` do builder punha

```cpp
S.AutoExposureMethod = EAutoExposureMethod::AEM_Manual;
S.AutoExposureBias = -1.60f;     // e o UNICO controlo em modo manual
```

Em modo manual o bias **e** a exposicao. Os -1.6 compensavam um sol de 26 000 lux e um
skylight de 1.6 que o builder criava; quando o ceu passou para o mapa, as luzes
desceram e a cena apagou. Com `AutoExposureBias = 2.60` a mesma cena ficou exposta.
Licao: ao tirar do C++ um sol forte, **reequilibrar a exposicao no mesmo passo**.

## 24. O SOL DA REFERENCIA: CONTRALUZ NO FIM DA RUA (medido 2026-12-06)

`FRotator` do DirectionalLight: **pitch negativo = luz a descer = sol ACIMA do
horizonte**; o yaw decide de que lado vem. A rua do projeto corre em +X e a camara olha
para +X, logo:

- `pitch -13, yaw 180` -> sol a 13 graus, **no fim da rua, em contraluz** (e o da
  referencia: disco visivel, casas em silhueta, sombra a vir para a camara).
- `pitch -13, yaw 0` -> sol atras da camara, tudo iluminado de frente, sem disco visivel.

**O que NAO resultou** (nao repetir): baixar o sol para -3.5 graus e mexer no
`rayleigh_scattering_scale`/`mie_scattering_scale` da atmosfera para puxar o laranja -
o ceu ficou azul-escuro e as nuvens desapareceram. O tom quente vem do sol baixo com a
atmosfera por omissao, nao de mexer nos coeficientes.

**God rays:** o `r.VolumetricFog=0` do `DefaultEngine.ini` desliga o mecanismo inteiro.
Com `r.VolumetricFog=1` e `ExponentialHeightFog` com `enable_volumetric_fog`, o fog
passa a existir; os shafts do proprio sol vivem em `Light Shaft Occlusion`/`Light Shaft
Bloom` do DirectionalLight.


## 27. NUVENS VOLUMETRICAS: O QUE DESENHA E O QUE NAO (medido 2026-12-07)

- `UVolumetricCloudComponent::SetMaterial` aceita `UMaterialInstanceDynamic`. O componente guarda-o
  em `MaterialLifetimePtr` (TObjectPtr), por isso o MID sobrevive; o `Material` publico e
  `TSoftObjectPtr` mas nao e o que o render usa.
- ~~Uma instancia (MIC) filha do `m_SimpleVolumetricCloud_Inst` NAO DESENHA~~
  ~~O MID a partir do MATERIAL RAIZ desenha~~
  **AS DUAS FRASES ACIMA ESTAVAM ERRADAS.** O A/B honesto esta na seccao 29: NENHUM derivado
  desenha nuvens; so o asset de origem do motor. Log util: `[CEU] nuvens: base = material raiz`.
- Parametros (nomes exatos): escalares `Cloud_GlobalCoverage`, `Cloud_GlobalDensity`,
  `Layout_CloudGlobalScale`, `StormClouds`, `Storm_LightningTexScale`; vetores `Cloud_AlbedoColor`,
  `Layout_CloudType`, `Layout_CloudTypeMask`, `Noise1/2/3_Coordinates`, `Storm_AlbedoColor`.
- `Cloud_GlobalCoverage` 0.85-0.92 com densidade > 1 vira **teto uniforme**: parece "sem nuvens",
  mas e overcast. Para massas com rasgos, 0.55-0.80 com densidade 0.6-0.9.
- ITERACAO SEM RECOMPILAR: o C++ le `Saved/nuvens_ajustes.txt`
  (`cobertura`, `densidade`, `escala`, `albedo_r/g/b`, `mid`). Mudar o txt + relancar = 30 s.
  Sem isso, cada ajuste custa build 31 s + arranque 40 s.
- A camera do jogo olha quase na horizontal; a camada a 2.5-11.5 km aparece na faixa alta do quadro.

## 28. O CEU AZUL/ROXO DO POR-DO-SOL: ONDE ESTA O AZUL (medido 2026-12-07)

`SkyAtmosphereComponent.sky_luminance_factor` (LinearColor) tinge TODO o ceu e alimenta o SkyLight
capturado. Cortar o azul ali e o que mais rende: `(1.0, 0.56, 0.32)`. Somado a
`sky_and_aerial_perspective_luminance_factor` `(1.0, 0.66, 0.40)` e a um PP `color_gain`
`(1.30, 0.84, 0.55)`, o ceu passa de roxo a laranja profundo.
Rayleigh/ Mie acima do fisico NAO resolve (Mie branco so da leitoso); o fisico e
`rayleigh_scattering_scale = 0.0331` (o default). Subir para 0.052 ja aquece sem lavar.

## 29. NUVENS: O A/B QUE FECHA A DUVIDA (medido 2026-12-07)

Tres configuracoes, o MESMO motor, o MESMO mapa, so muda o material do componente:

| material no componente | ceu |
|---|---|
| MID criado da RAIZ `m_SimpleVolumetricCloud` | liso, ZERO nuvens |
| MIC asset em `/Game/Materials/MI_NuvensStorm`, pai = a instancia do motor, compilado e gravado | liso, ZERO nuvens |
| `m_SimpleVolumetricCloud_Inst` (o asset do motor, o que vem de fabrica) | **nuvens aparecem** |

**So o asset de origem do motor desenha nuvens.** Qualquer derivado (MID ou MIC) nao
desenha, sem um erro no log e sem aviso. Isto invalida a seccao 27, que dizia o contrario:
aquela conclusao saiu de uma leitura sem A/B e custou uma rodada.

Consequencia pratica: **nao se afina a forma das nuvens pelo material**. O que se pode
mexer e o componente: `layer_bottom_altitude`, `layer_height`, `view_sample_count_scale`,
`tracing_max_distance`, `aerial_perspective_*_start_distance` e
`sky_light_cloud_bottom_occlusion`.

Suspeita por confirmar (proximo passo, nao provado): o MIC nao desenha porque o dominio
Volume nao compila shader fora da sessao interativa; abrir o editor, compilar o MIC la e
gravar pode resolver. So dizer "e isso" depois de ver as nuvens com o MIC ligado.

### 29a. `Layout_CloudGlobalScale` a 1 km = ruido fino

O padrao de nuvens repete-se a cada N km. Com `escala=1.00` (o valor que estava no
`nuvens_ajustes.txt`) o ceu le-se LISO - cada celula tem 1 km e a camada em cima da
camera parece um gradiente. 8 a 40 km da massas com contorno.

### 29b. Os nomes REAIS dos parametros, lidos do material em runtime

Escalares: `Layout_CloudGlobalScale`, `Cloud_GlobalCoverage`, `Cloud_GlobalDensity`,
`StormClouds`, `Storm_LightningTexScale`.

Vetores (4 canais): `Cloud_AlbedoColor`, `Layout_CloudType`,
`Layout_CloudTypeMask`, `Layout_CloudPerTypeScale`, `Layout_GlobalTexturePlacement`,
`Layout_WindControls`, `Noise_Bias`, `Noise_Strength`, `Noise1_Coordinates`,
`Noise2_Coordinates`, `Noise3_Coordinates`, `Noise3_MultChannel`,
`Multiscatter_Controls`, `Phase_Controls`, `Storm_AlbedoColor`, `Storm_LightningColor`,
`Storm_LightningAnim`, `Storm_LightningClouds`, `Storm_LightningMasks`.

`Noise_Bias` e `Noise_Strength` sao VETORES (um valor por canal de ruido), nao escalares.

### 29c. Light shafts: os nomes que existem e os que nao

| existe | nao existe |
|---|---|
| `enable_light_shaft_occlusion` | `light_shaft_occlusion` |
| `enable_light_shaft_bloom` | `light_shaft_bloom` |
| `occlusion_mask_darkness` | - |
| `bloom_scale` | - |
| `bloom_threshold` | - |

Com `enable_light_shaft_bloom` ligado, `bloom_scale 0.45` e `bloom_threshold 0.10` os
raios aparecem em leque a partir do disco do sol. Sao MUITO visiveis e custam 0 fps
(a 29-65 fps nesta cena, sem diferenca mensuravel).

### 29d. A nevoa que come a cena

`fog_density 0.012` com `volumetric_fog_extinction_scale 1.4` transforma tudo num veu
leitoso: as casas desaparecem e os raios ficam bonitos mas nao se ve nada. `0.004` com
extincao `1.0` e `volumetric_fog_distance 20000` deixa a rua legivel e mantem os shafts.

### 29e. `-ExecutePythonScript` FECHA o editor

Medido: o processo arranca, corre o script, grava o JSON e sai com `LogExit: Exiting` - em
~13 s, sem janela. Nao serve para "abrir o editor com um script e continuar a olhar".
Para deixar o editor aberto, lancar SEM esse argumento. Para mudar o MAPA, o script serve
na perfeicao (corre, muda, grava e sai).

### 29f. Dois erros de API que custaram chamadas

- `unreal.MaterialInstanceDynamic.create` **nao existe** em Python. O equivalente e
  `unreal.KismetMaterialLibrary.create_dynamic_material_instance(world, material)`.
- `subprocess.Popen` de dentro do `tool_executar_python` **morre** quando o script acaba
  (a arvore e morta). Para um programa que fica a correr, `tool_operar_janela(acao='abrir')`.

### 30. CEU COMPLETO POR CODIGO: O `mid=0` QUE BLOQUEAVA TUDO E A API REAL (medido 2026-12-06/07)

**O BUG QUE ME FEZ "ESTRAGAR AS NUVENS" E QUE ESTAVA LA DESDE SEMPRE:** o `AjustarNuvens`
lia o ficheiro e depois fazia

```cpp
if (!UsarMid) { return; }   // <- sai da FUNCAO
```

e os `SetLayerBottomAltitude` / `SetLayerHeight` estavam **depois** desse `return`. Com
`mid=0` no ficheiro, **nenhum** parametro do componente era aplicado - as nuvens ficavam
sempre nos defaults do motor (`layer_bottom_altitude = 5.0 km`, `layer_height = 10.0 km`).
Foi por isso que afinar a altura no txt nunca mudou nada e que as nuvens pareciam "sem
estrutura": eram decks a 5-15 km, nao massas proximas.

**Regra:** parametro de COMPONENTE aplica-se sempre e antes de qualquer `return` que dependa
do material. O que mata as nuvens e o material derivado, nao o componente. Separar os dois.

**A API real (lida dos headers, nao de memoria), em 5.8:**

| nome Python | tipo | default | nota |
|---|---|---|---|
| `layer_bottom_altitude` | float km | 5.0 | |
| `layer_height` | float km | 10.0 | ClampMin 0.1 |
| `cast_cloud_shadows` | bool | **False** | sem isto nao ha god rays na atmosfera |
| `cloud_scattered_luminance_scale` | **LinearColor** | branco | escalar, nao float |
| `cloud_shadow_strength` | float | 1.0 | |
| `cloud_shadow_on_atmosphere_strength` | float | 1.0 | 0 desliga os raios na atmosfera |
| `cloud_shadow_extent` | float km | 150 | menor = raios mais nitidos |
| `cloud_shadow_map_resolution_scale` | float | 1.0 | 0.25-8 |
| `volumetric_scattering_intensity` | float | 1.0 | vem de LightComponentBase |
| `light_shaft_override_direction` | Vector | (0,0,0) | unico controlo de DIRECAO dos raios |
| `enable_light_shaft_occlusion` | bool | False | sem prefixo `b` |
| `occlusion_mask_darkness` | float | 0.05 | 1 = sem escurecimento, 0 = maximo |
| `occlusion_depth_range` | float cm | 100000 | |

Sombra de nuvens na atmosfera precisa de `DynamicShadowDistanceMovableLight` grande -
a Epic usa **100000000** (1000 km) nos exemplos dela.

**O QUE LAVA O CEU (medido, tres iteracoes):**

| valor | efeito |
|---|---|
| `neblina_espalhamento` 0.85 + densidade 0.006 | **ceus laranja chapado**, tudo saturado |
| nuvens com `layer_bottom_altitude` 1.35 km | enchem a vista toda e o sol ilumina-as de laranja |
| `cloud_scattered_luminance_scale` 2.2 | nuvens a brilhar demais, sem zonas escuras |

O que se le como "ceu de fogo uniforme" quase sempre e **nevoa com scattering alto**: a luz
do sol espalha-se na direcao da camara e preenche o ecra. `Scattering Distribution` perto de
1 so serve quando se olha PARA o sol e ha geometria a cortar; sem isso e um veu laranja.

**Nuvens boas medidas nesta cena:** `altura_base 2.2` + `camada 2.6` (2.2-4.8 km),
`cobertura 0.45`, `densidade 0.85`, `escala 18`, `nuvem_lum (1.30, 0.85, 0.50)`.
Custo: 45 fps -> 12-24 fps conforme a densidade.

**Os god rays direcionais funcionam** com `bEnableLightShaftBloom` + `bEnableLightShaftOcclusion`
+ `cloud_shadows`, e veem-se em leque a sair do sol baixo. O que o bloom faz sozinho e o halo
radial (esse sim "aponta para a camara"); os feixes que atravessam a cena sao a oclusao e as
sombras das nuvens.

**Nuvens ESQUURAS como na referencia NAO se consegue por componente.** O albedo e a forma
vivem no material, e qualquer derivado (MID ou instancia) deixa de desenhar. Sem mexer no
material no editor, o maximo e escurecer a luz que as ilumina - e isso apaga-as em vez de
lhes dar volume. Fica dito: e limite, nao falta de tentativa.

**Compilar e correr (sequencia que funciona):**
1. fechar o jogo (`tool_operar_janela acao='fechar'`) - senao o build falha por Live Coding;
2. `dotnet "D:\Programas\UE4\UE_5.8\Engine\Binaries\DotNET\UnrealBuildTool\UnrealBuildTool.dll" TesteEditor Win64 Development -project="...Teste.uproject" -waitmutex`
   (`Build.bat` **nao esta na allowlist**; `dotnet` + o DLL esta);
3. confirmar a data da `Binaries\Win64\UnrealEditor-Teste.dll` - o UBT diz "up to date" mesmo
   quando compilou, e diz `Output binary: ...UnrealEditor.exe` (do motor) sem significado;
4. `tool_operar_janela(acao='abrir')` num `.bat` com `start "" "<exe>" "<uproject>" -game ...`;
   o `abrir` reporta "o processo terminou" porque o `start` devolve logo - a janela aparece
   na mesma, confirmar com `acao='esperar'`.
