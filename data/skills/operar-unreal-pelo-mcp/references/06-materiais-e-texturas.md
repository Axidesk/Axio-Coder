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
