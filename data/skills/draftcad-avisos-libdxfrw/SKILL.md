---
name: draftcad-avisos-libdxfrw
description: "Tirar o diluvio de avisos do DRAFTCAD sem os silenciar: o -Wall vinha da libdxfrw e o nivel de avisos define-se por alvo."
author: Axio Coder
---
ESTADO A 2026-10-10 (DRAFTCAD, Qt6+Vulkan+libdxfrw).

## O DILUVIO DE AVISOS NAO ERA DO DRAFTCAD
O build do DRAFTCAD cuspia centenas de avisos (C4514, C4820, C4266, C4263, C4264, C5267, C4711,
C4710, C4456) - TODOS em `libs/libdxfrw/...` ou em headers do proprio MSVC, nenhum em `src/`.
Causa: `add_definitions(-Wall)` no `libs/libdxfrw/dwg2dxf/CMakeLists.txt`. Isso e um erro de
quem escreveu o CMakeLists (o `add_definitions` e para `-D`)**: o CMake traduz `-Wall` para
`WarningLevel=EnableAllWarnings` no MSVC, ou seja `/Wall`, que liga os avisos INFORMATIVOS de
inlining (C4711 'selecionada para expansao inline automatica' e C4710 'funcao nao embutida') -
ruido puro para quem nao esta a afinar inlining.

## COMO SE VE (e como NAO se resolve)
Ler `<WarningLevel>` nos .vcxproj gerados em `build/axio-release/`:
  dxfrw.vcxproj      -> Level3            (o `/W3` do proprio libdxfrw ganha ao /W4 do pai)
  dwg2dxf.vcxproj    -> EnableAllWarnings (= /Wall)
  DraftCAD.vcxproj   -> Level4
NAO FUNCIONA: `target_compile_options(dwg2dxf PRIVATE /W3)` no CMakeLists do DRAFTCAD. O CMake
mapeia `/W3` E `/Wall` para o MESMO campo `<WarningLevel>` e o do subdiretorio vence; o alvo
continua EnableAllWarnings (medido: o /W3 nem aparecia no `<AdditionalOptions>`).

## O QUE RESOLVEU
No `libs/libdxfrw/dwg2dxf/CMakeLists.txt`: `-Wall` so fora do MSVC (`if(NOT MSVC) ... endif()`).
No `CMakeLists.txt` do DRAFTCAD o `/W4` saiu do `add_compile_options` global (que o impunha as
bibliotecas de terceiros) para `target_compile_options(DraftCAD PRIVATE /W4)` - nivel 4 e
exigencia DESTE codigo. O `/FS` fica global.

## MEDIDO DEPOIS
dwg2dxf -> Level3, **0 avisos**, 21s. DraftCAD com os objetos apagados, recompilado a /W4:
**0 avisos / 0 erros**, 275s, `DraftCAD.exe` 1 545 728 B. O `dxfrw` sempre esteve limpo (Level3).

## FERRAMENTA: O CENSO DE AVISOS NAO LE CMake
`tool_gerir_projeto acao='avisos'` recusa um projeto CMake ("nao encontrei nenhum .vcxproj ...
o CMake teria de vir do compile_commands.json"). Para medir avisos num projeto CMake: ler o
`<WarningLevel>` dos .vcxproj gerados e correr `cmake --build --preset <p> --target <t> -- /v:m`
com um trecho que CONTA os avisos - a saida do `construir` volta enorme (371 mil caracteres
omitidos) e nao serve para contar.
