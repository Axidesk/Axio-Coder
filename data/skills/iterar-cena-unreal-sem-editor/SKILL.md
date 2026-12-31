---
name: iterar-cena-unreal-sem-editor
description: "Itera uma cena em Unreal C++ sem abrir o editor: corre em -game, le a janela, prova por numeros. Usar quando for preciso construir/afinar cena, camara ou movimento num projeto UE e o editor demora minutos a abrir."
author: Axio Coder
---

MEDIDO A 2026-12-04 num projeto UE 5.8 (skate cinematografico, GTX 1660 Ti 6 GB).
O editor levava minutos e travava no splash; o jogo abria em 20 s.

## Ordem de ataque

1. Ler as tres regras abaixo antes de tocar em pose, clipe ou build.
2. Abrir o reference do assunto na tabela do fim ANTES de agir: la estao os numeros medidos e a receita.
3. Provar por medicao (pixeis, folha de contacto, contagem no log) - o log sozinho mente.
4. Achado novo: acrescentar no reference do assunto, sem engordar este indice.

## 0. AS TRES REGRAS QUE EVITAM SEMANAS PERDIDAS (2026-12-08)

1. **IDENTIFICAR A POSE TEM DE SER POR MEDICAO DE PIXEIS, NAO POR LOG.** O log
   `clipe gerado: 16 ossos, gravado=sim / a tocar a 1.00x` so prova que o asset foi
   escrito e que o componente recebeu o pedido. NAO prova que a pose apareceu. Durante
   semanas o log dizia "a tocar" com o boneco ereto. A prova e a DIFERENCA entre quadros:
   capturar 6-10 e medir `np.abs(f[i]-f[i-1]).mean()`. Valores medidos: 4-6 por par =
   respiracao/balanco do componente; 15-38 = o esqueleto a mexer-se de facto. ZERO
   sustentado = parado.
2. **REGENERAR UM ASSET QUE JA EXISTE NAO FUNCIONA SEM O APAGAR.** `CreatePackage` +
   `SavePackage` sobre um `.uasset` que ja esta no disco devolve `gravado=NAO` (silencioso
   para o render). Antes de cada ciclo: apagar o ficheiro, com o jogo FECHADO (senao esta
   carregado e o save falha).
3. **O EIXO DO OSSO NAO E O QUE PARECE.** O rig Mixamo do template dobra o JOELHO em
   **Yaw**, nao em Pitch. Aplicar 52 graus de Pitch nao muda nada visivel e parece "pos
   errada". Testar um eixo de cada vez, o mesmo valor nos tres, e OLHAR.

## 0b. A FERRAMENTA DE CAPTURA EM SEQUENCIA (`gerados/unreal/scripts/capturar_jogo.py`)

Captura N quadros da janela (mesmo tapada) e monta uma folha de contacto - o mesmo
formato com que se ve o video de referencia. Sem isto nao ha como julgar movimento.

- o boneco ocupa ~10% da largura: **recortar e ampliar 3x**, senao a API reduz a imagem
  e nao se ve a pose. Caixa medida no skate, com a camera a 430 unidades: x 0.42-0.60,
  y 0.15-0.75.
- para LOCALIZAR o boneco sem adivinhar: varrer as colunas na metade inferior e escolher
  a que tem mais pixeis claros (`sum(px[x,y]) > 300`). Medido: x fracao 0.505.
- ler o log logo a seguir, a procura de `gravado=sim|NAO` - e o unico sinal de que o save
  falhou.

## 0b-bis. O CONTADOR DO LOG MENTE: MEDIR O CLIPE, NAO O QUE SE ESCREVEU (2026-12-08)

O log `16 ossos animados de 54, gravado=sim` conta os DELTAS que casaram por nome -
**nao** as tracks escritas no asset. O mesmo clipe que "gravou 16 ossos" media
`duracao=0.000s, frames=0, faixas=0`: VAZIO.

Ler SEMPRE, no fim de `GerarClipeDeSkate`:

```cpp
const IAnimationDataModel* Modelo = Sequencia->GetDataModel();
UE_LOG(..., TEXT("duracao=%.3fs frames=%d faixas=%d"),
       Sequencia->GetPlayLength(),
       Modelo ? Modelo->GetNumberOfFrames() : -1,
       Modelo ? Modelo->GetNumBoneTracks() : -1);
```

`GetNumberOfSampledFrames` NAO existe em 5.8 (nao compila): o acesso e pelo
`GetDataModel()`, e o tipo e `IAnimationDataModel*` (nao `UAnimDataModel*` - da erro C2440).

**O MURAL medido:** `NewObject<UAnimSequence>` numa UE 5.8 NAO cria o `SequencerDataModel`.
O `GetController()` devolve um controlador sem modelo, `SetBoneTrackKeys` nao escreve nada
e `GetDataModel()` fica vazio; mais tarde o jogo imprime
`No Movie Scene found for SequencerDataModel`. Remover `NotifyPopulated()` e mover
`SetNumberOfFrames` para o fim (que era a suspeita) **NAO resolveu** - o clipe continuou a
0 frames.

O que NAO se gasta mais tempo a tentar (tudo medido, 2026-12-08):
- `NotifyPopulated` antes/depois das curvas;
- `SetNumberOfFrames` no inicio ou no fim;
- `-run=CompressAnimations` (existe, mas >280 s num projeto com cena: nao serve para iterar);
- `PostEditChangeProperty` (so marca o package dirty).

O caminho que resta e o EDITOR: criar o AnimSequence no Persona (ou por Pose Asset), onde
o DataModel e criado pelo proprio asset. E o proximo passo, com o MCP do Unreal.

## 0c. PORQUE O ANIMSEQUENCE PODE NAO TOCAR (fontes oficiais)

`PlayAnimation`/`SetAnimation` + `Play(true)` poe o componente em **AnimationSingleNode**
e bypassa o Anim Blueprint (blueprinttocpp.com/node/components/play-animation). Mas o
`UAnimSequence` so reproduz se tiver **compressed data (DDC)**; sem ele devolve a pose de
referencia. Confirmado no forum da Epic (t/creating-a-uanimsequence-from-scratch...): quem
desliga `RequestAnimCompression` "never builds DDC... fixed by opening the project, it
will build the DDCs whenever the animation is needed".

O commandlet `-run=CompressAnimations` existe (`CompressAnimationsCommandlet.h`) mas
**demora mais de 280 s** num projeto com cena grande - nao serve para iterar. Na pratica o
clipe gerado em `-game` (target `*Editor`, `WITH_EDITOR=1`) acabou por tocar com os raw
data; o caminho e gerar, apagar, relancar e MEDIR os pixeis.

## Quando ler qual ficheiro

| assunto | ficheiro |
|---|---|
| iterar em -game, provar pela janela, VRAM, botao, build que compila mas nao corre, textura por codigo, paleta | `references/01-iterar-execucao-e-build.md` |
| cena que "desaparece", paleta/sol, pawn e unidades, fotografar sem janela, material PBR, nevoa, reflexo, FBX, personagem | `references/02-cena-fotografia-e-importacao.md` |
| ceu: as causas reais, igualar referencia, pitch do sol, nuvens em 6 GB, domo, SM_SkySphere, numeros de referencia | `references/03-ceu-atmosfera-e-nuvens-1.md` |
| nuvens volumetricas a fundo, commandlet para gravar mapa, nomes de propriedades, exposicao, sol da referencia | `references/04-ceu-atmosfera-e-nuvens-2.md` |
| exposicao e calibracao, compilar sem Build.bat, -fotos, clipe de animacao por codigo, luz de preenchimento | `references/05-exposicao-calibracao-e-animacao.md` |
| editor aberto bloqueia build, contraluz e silhueta, skate x caminhada, AnimSequence, ler nomes de bones | `references/06-editor-build-e-animsequence.md` |
| MCP do Unreal, live coding, poses (tesoura, eixos, roll), medir animacao, control rig, teclas injetadas | `references/07-mcp-poses-e-skatista.md` |
| maos e dedos, HD, regra dos eixos Mixamo, camara de perto, ordem de calibracao, mocap do Mocai | `references/08-maos-posicao-e-mocap.md` |

Os ficheiros sao a memoria medida completa (numeros, causas, receitas). Ler so o que a tarefa pede.

## Mais uma referencia (movida das preferencias, 31/12/2026)

| assunto | ler |
|---|---|
| fps e placa antes de testar, receita UE5 para placa fraca, ajustes de valor em txt | `references/09-otimizar-e-ajustar-valores.md` |
