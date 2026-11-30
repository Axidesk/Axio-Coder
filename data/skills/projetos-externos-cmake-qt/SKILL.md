---
name: projetos-externos-cmake-qt
description: Le, constroi, instala modulos e DEPURA um projeto externo CMake/Qt pelo motor de projetos do Axio, que escolhe o kit sozinho. Usar em qualquer projeto C++/Qt que nao seja o Axio.
author: Axio Coder
---
ESTADO A 2026-10-07 (revisto: as fases do depurador e o AddressSanitizer). Esta nota substitui as anteriores desta area ("Fase 0 e 2 provadas" e "a Fase 0 provada"): o que vale agora e isto. O LOG COMPLETO vive em `LOG_PROJETOS.md` (raiz do Axio) - leia-o antes de mexer nesta area.

Responde a: "o Axio tem de carregar qualquer projeto de forma inteligente, escolher os kits e os modulos sozinho, e saber criar do zero" e "tudo o que for necessario para que um utilizador experiente consiga fazer aqui qualquer coisa que faria la, seja depurar ou qualquer coisa, com o minimo de janelas ou botoes novas".

## Onde vive
`src/backend/builds/` (motor de projetos que NAO sao o Axio): `detetar.py` (que projeto e, o que exige e os alvos que o CMakeLists declara), `kits.py` (o que esta instalado e qual serve), `presets.py` (escreve o CMakeUserPresets LOCAL), `construir.py` (comandos), `cmake_api.py` (File API: alvos/fontes/grupos/flags), `msbuild.py` (le `.sln`/`.vcxproj`/`.vcxproj.filters` e agrupa pasta de codigo solta), `arvore.py` (arvore virtual agrupada para o explorer), `instalar.py` (catalogo do instalador da Qt). Ferramenta unica: `tool_gerir_projeto` (detetar/kits/preparar/construir/correr/instalar). A rota que serve a arvore e `/api/explorer` (routes/editor.py).

## A ARRUMACAO DA ARVORE (2026-10-06) - a parte que mais vale saber
A REGRA: **quem sabe onde cada ficheiro fica e o projeto, nunca a extensao do nome.** O explorer
mostra grupos virtuais (prefixo `@arvore`) sem mexer no disco. Fontes por ordem:
- CMake -> File API (`sourceGroups`), via `cmake_api.py`;
- Visual Studio (`.sln`/`.vcxproj`) -> os filtros do `.vcxproj.filters` (Source Files / Header Files /
  Resource Files), via `msbuild.py`. O `.vcxproj` diz QUE ficheiros sao; o `.filters` diz ONDE ficam.
  Le-se do TEXTO do XML - nao exige Visual Studio nem avaliar condicoes. NAO confundir com a File API
  do MSBuild (`msbuild -getItem`), que avalia o projeto e fica para a Fase 4 (as flags reais);
- pasta de `.cpp`/`.h` sem projeto -> agrupada pelo tipo (Fontes/Cabecalhos), como o VS faria;
- **CMake ainda NAO configurado (projeto do zero) -> o `CMakeLists.txt` lido como TEXTO** (ver abaixo).

`arvore.py` monta uma arvore de nos (nome/detalhe/filhos/ficheiros), escolhe a fonte pelo que a pasta
tiver e resolve a chave `@arvore/<...>` por caminho. Duas decisoes que valem:
- **O que esta num grupo SAI da lista solta.** `arvore.ficheiros_agrupados(pasta)` diz a rota quais os
  ficheiros ja representados num grupo, e a raiz deixa de os repetir. Sem isto, uma pasta solta de
  cpp/h aparecia duas vezes; com isto, o DRAFTCAD tira `main.qml`/`qml.qrc` da raiz (ficam em Resources,
  como no Qt Creator).
- **Nome repetido mostra o caminho**: dois ficheiros com o mesmo nome no mesmo grupo deixam de ser
  indistinguiveis (o rotulo passa a ser o caminho relativo).

Cor/icone: os grupos deixaram de ser todos AZUIS (era a queixa: "tosco com aquilo tudo azul"). O no de
projeto NAO tem glifo proprio (a caixa 3D lia-se como "pacote" e foi queixa): todos os niveis usam a
mesma pasta e separam-se por COR e PESO - projeto em `--text-branco` a negrito, alvo no azul de acao,
pasta em `--text-corpo`, grupo em `--text-suave`. O no de projeto vai com `nivel: "projeto"` e o
sub-grupo com `nivel: "grupo"`. Zero CSS azul na arvore.

**Guias de indentacao (2026-10-06)**: a arvore do explorer passou a ter `|`, `|-` e `L` como o painel
de informacoes do projeto. Geometria: fio vertical de 1px, traco horizontal de **20px** (era 8 e lia-se
expremido - o painel do projeto sempre teve 20), recuo do nivel = traco + metade do icone = **28px**
(era 16), cotovelo no ultimo filho. Percentagens, nunca px fixos (a altura da linha e 25.5px). Um
`border-left` no container NAO da este desenho.

**Ordem dos grupos**: Fontes -> Cabecalhos -> Recursos -> Outros (`msbuild._ORDEM`). Antes o caminho
CMake mostrava Fontes primeiro e o do Visual Studio ao contrario (alfabetica), e a mesma arvore mudava
de aspecto conforme o projeto.

Medido (2026-10-06, por HTTP com a app a correr): Tibia74 -> 1 no de projeto (aplicacao) com 81
cabecalhos e 72 fontes, `src/account.h` no filtro `Header Files`; a pasta `src` sozinha da os mesmos
grupos; DRAFTCAD -> os 4 alvos do CMake, aninhados por pasta (`libs/libdxfrw`), com Fontes/Cabecalhos/
Outros; Axio (Python) e pasta sem C/C++ -> ZERO grupos (nao polui quem nao e C++).

## PROJETO DO ZERO: a arvore antes da primeira configuracao (2026-10-06)
Pergunta que abriu isto: "num projeto do zero, se eu decidir criar em C++, a doc atualiza sozinha?".
MEDIDO antes de mexer (pasta limpa, `CMakeLists.txt` + `src/*.cpp/.h`, sem `build/`): a raiz NAO
mostrava nada - a File API so existe depois de o CMake correr. Agora `arvore._projeto_por_texto`
cobre esse intervalo, e so ele:
- nome e tipo saem do texto: `project(Nome)` + `add_executable` / `add_library STATIC|SHARED|MODULE|INTERFACE`
  (`detetar._alvos_do_texto`, campo `alvos` do `detetar()`);
- ficheiros: os de codigo sob a pasta, fora das pastas de build e das escondidas, agrupados por tipo;
- **so com UM alvo.** Com varios (ou com o nome vindo de variavel, `add_executable(${NOME}`), nao ha no
  de projeto: os ficheiros de alvos diferentes apareceriam juntos e o no mentiria sobre a pertenca.
  Fica a pasta normal ate o CMake responder pela File API, que e quem sabe a pertenca real.
O no da File API continua a mandar assim que existe: o texto e o intervalo, nao a substituicao.

ARMADILHA DO CACHE (medida): `arvore._marca` so olhava a mtime da pasta consultada e dos ficheiros de
projeto. Como a arrumacao por texto le o que esta DENTRO das subpastas, criar `src/nucleo/novo.cpp` nao
mudava a mtime da raiz e a arvore so mudava ao navegar para fora e voltar. Agora a marca leva as mtimes
das pastas ate `PROFUNDIDADE_DA_MARCA` (3 niveis). Qualquer arrumacao RECURSIVA precisa disto.

Detalhe de brinde: um `CMakeLists.txt` sozinho ja nao vira um grupo "Outros" - `grupos_soltos` so
agrupa o que tem tipo conhecido; o resto fica na lista solta da pasta, onde sempre esteve visivel.

Prova (rota real `/api/explorer`, `pasta_raiz` a apontar a uma pasta temporaria): raiz = `MinhaApp`
(aplicacao) + `src` + `CMakeLists.txt`; Fontes e Cabecalhos certos, incluindo ficheiros de subpasta;
criar `src/nucleo/novo.cpp` muda a arvore na hora; 2 alvos ou alvo por variavel -> sem no; `build/`
com ficheiros gerados -> os gerados nao entram; DRAFTCAD/Tibia74/pasta `src`/Axio sem regressao.

## A VISTA DE PROJETO ESCONDE O QUE O PROJETO NAO DECLARA (2026-10-06)
Havendo projeto, a raiz do explorer mostra SO ele (quem monta os nos de topo e `arvore.entradas_raiz`; a `arvore.tem_projeto` ja nao era chamada por ninguem desde a correcao de desempenho de 2026-10-06 e foi removida a 2026-10-07);
sem projeto, continuam as pastas e a lista solta. Os filtros que o projeto declara entram mesmo vazios
(o Tibia74 declara `Resource Files` sem nada e o VS mostra o no). NAO se copiam `References` nem
`External Dependencies`: a doc da Microsoft di-lo a letra ("special folders that don't participate in
filtering"). O DRAFTCAD passa a ter a doc na vertical sozinha quando a raiz tem arvore de projeto
(`workspace.js:aplicarDockDeProjeto`), guardado por raiz e respeitando o botao do utilizador.
Prova medida (a funcao do disco, 8 casos): projeto troca para vertical; subpasta nao mexe; refresh da
mesma raiz nao mexe; o botao do utilizador e respeitado; Python/JS/raiz do Axio ficam na horizontal.

## OS PRESETS PARA LA FORA E O NO DOS MODULOS (2026-10-06)
- O no "Modulos do CMake" so existe quando e o CMake que monta a arvore - medido: DRAFTCAD 1, Tibia74
  (.sln) ZERO, Axio zero. O nome e emitido pela familia que leu, logo nao ha nome a mudar dinamicamente:
  uma familia nova emite o nome dela. **Ninja NAO e familia** - e o executor que o CMake chama
  (`cmake --build` corre o gerador: make, mingw32-make, nmake ou ninja), logo um projeto Ninja E um
  projeto CMake e o no continua certo. (Idem make; Premake/Bazel nao sao suportados pelo Qt Creator.)
- O nosso `CMakeUserPresets.json` e lido pelo **Visual Studio E pelo Qt Creator** (a doc dos dois di-lo),
  e o CMakeUserPresets inclui sozinho o CMakePresets do projeto.
- A `version` declarada passou de **6 para 3** (`presets._VISAO`): e a mais baixa que cobre o que
  escrevemos (buildPresets=2; condition/toolchainFile/installDir=3) e declarar acima disso so tira
  compatibilidade - um IDE que nao conheca a versao IGNORA o ficheiro todo e volta aos presets de
  omissao ("Visual Studio will fall back on its default behavior"). Ficheiro so com presets nossos passa
  a declarar a nossa versao; com preset de outro dono, `include` ou test/package/workflow fica com a que
  tem (baixa-la podia invalidar o que nao e nosso). Provado em 4 cenarios.
- O `.sln` NUNCA se escreve a mao: nasce do CMake com o gerador do Visual Studio, dentro da pasta de
  build (o preset do DRAFTCAD usa "Visual Studio 17 2022" x64 e ja existe `build/axio-debug/DraftCAD.sln`
  com os `.vcxproj`/`.filters`).
- O que viaja entre IDEs e o `CMakeLists.txt` + os presets; o **compilador/kit NAO viaja** (vive na
  maquina) - e por isso que abre sem configurar aqui e precisaria de kit noutra maquina.
- Qt Creator: os presets importam-se na **primeira abertura** do projeto (quando nao existe
  `CMakeLists.txt.user`); se o `.user` existir, o caminho e **Build > Reload CMake Presets**.
- As **property pages do VS sao o ficheiro visto de dentro**: cada campo tem uma linha de CMake
  (`AdditionalDependencies` -> `target_link_libraries`, includes -> `target_include_directories`,
  C++ Standard -> `CMAKE_CXX_STANDARD`, definitions -> `target_compile_definitions`, Build Events ->
  `add_custom_command`, Working Directory -> `VS_DEBUGGER_WORKING_DIRECTORY`). Prova: no Tibia74 a lista
  foi escrita a mao, no DRAFTCAD esta la sem ninguem tocar (`build/axio-debug/DraftCAD.vcxproj:141`
  `<AdditionalDependencies>` com Qt6Core/vulkan-1/dxfrw/d3d11/ws2_32). Sem equivalente: nichos do MSVC
  (Embedded IDL/COM, WinRT, Manifest Tool, XML Document Generator) e os `VC++ Directories`, onde o CMake
  deliberadamente nao deixa escrever.

## O DEPURADOR (FASE 6, 2026-10-06) - o plano, medido na maquina
Pedido do utilizador: "tudo o que for necessario para que um utilizador experiente consiga fazer aqui
qualquer coisa que faria la, seja depurar ou qualquer coisa, com o minimo de janelas ou botoes novos".
MEDIDO (procurado no disco, nao suposto):
- `OpenDebugAD7.exe`, `vsdbg.exe`, `gdb.exe`, `lldb-dap.exe`, `cppvsdbg.exe` -> **ZERO** em toda a maquina.
- **`cdb.exe` + `dbgeng.dll` EXISTEM**: `C:\Program Files (x86)\Windows Kits\10\Debuggers\x64\`
  (Windows SDK). E o motor de depuracao da Microsoft em modo consola (breakpoint por ficheiro:linha,
  passo-a-passo, call stack, variaveis, attach a processo, dump) e o mesmo motor que o VS usa por baixo.
  **Para C++ nao e preciso instalar depurador nenhum - falta so a INTERFACE.** Precisa dos `.pdb`, que a
  configuracao Debug do build ja produz.
- O Visual Studio Community 2022/2019 e o Build Tools tem `vsdebugeng.dll` + `msvsmon.exe` (remoto),
  fechados e sem CLI utilizavel fora do IDE. O Qt Creator traz `qtcdebugger.exe`, que e o observador de
  crashes do proprio Qt - NAO e um depurador.
- Python 3.14.2 com `debugpy` AUSENTE (ultima publicada 1.8.22, requires-python >=3.10 - instala-se).
  Node v24.13.0 traz `--inspect` e fala **CDP** - o MESMO protocolo que ja falamos em `preview-cdp.js`.
O PRINCIPIO: o depurador nao se inventa, escolhe-se - a lista oficial de adaptadores DAP
(https://microsoft.github.io/debug-adapter-protocol/implementors/adapters/) tem C/C++ (vscode-cpptools),
`lldb-dap` (LLVM, servidor DAP autonomo), Python (vscode-python) e JavaScript (vscode-js-debug).
O DESENHO (minimo de interface nova, tudo a reusar o que existe):
- breakpoint = clique na **margem do Monaco** (a dos numeros de linha) - zero interface nova;
- continuar/passo/entrar/sair = **a barra flutuante do find** (`findbar.js`), que ja tem o padrao feito;
- linha actual acesa = a marca de linha que o log/diff ja usam (`revelarLinhaComRolagem`);
- call stack + variaveis = **coluna 3**, na camada que ja mostra codigo/historico/git (a camada existe);
- qual programa depurar = a deteccao que os cards de sugestao ja usam (escolhe o `DraftCAD.exe`, nao o
  `dwg2dxf`).
FASES (cada uma prova o motor antes de lhe dar ecra):
- [x] 6a - C++ por consola: correr o alvo sob `cdb` num **card do terminal**, com breakpoints por
      `ficheiro:linha` e lista de comandos. Zero janela nova e serve primeiro para MIM (procurar o crash).
      Prova a exigir: parar no breakpoint, ler a stack, ler uma variavel. **FEITO E PROVADO (2026-10-06)**.
- [ ] 6b - ligar o Monaco ao motor (margem -> breakpoint, barra de controlo, linha acesa, stack/variaveis
      na coluna 3), por cima do motor que a 6a provou. **FEITO TUDO MENOS A ULTIMA PARTE (2026-10-07)**:
      clique na margem, botoes de controlo, botao de depurar na barra, ficheiro+linha a abrir sozinho e
      linha acesa ja existem; falta a camada de stack/variaveis na coluna 3.
- [ ] 6c - Python e JS pelos adaptadores (`debugpy`, inspector do Node): o adaptador faz o trabalho e o
      frontend e o MESMO da 6b - e a prova de que o ecra nao se repete por linguagem. **Python FEITO por
      outra via (2026-10-06/07)**: corre pelo `pdb`, no mesmo card e com os mesmos botoes - o adaptador nao
      foi preciso. **FALTA o JS** (inspector do Node, o CDP que o `preview-cdp.js` ja fala).
FORA do plano, dito em voz alta: profiler (VTune/perf), depuracao remota (`msvsmon` existe mas e outro
desenho) e time-travel. Nao se constroem a reboque.

## Como a arvore chega ao ecra (para nao repetir a investigacao)
`file_watcher` avisa `notificar_mudanca_arquivos` (SSE `files_changed`) -> `workspace.js` ->
`scroll.js:scheduleExplorerReload` (250 ms, re-agenda se houve navegacao recente) ->
`explorer.js:reloadExplorer` (limpa o cache de listagens) -> `loadExplorer` no cwd atual. **So a arvore
se redesenha**: nada disto mexe no resto da interface, logo criar ficheiros durante uma tarefa nao
interrompe o trabalho. As acoes do backend (`tool_salvar_arquivo`, refactor, trash, undo) tambem
chamam `notificar_mudanca_arquivos`.

## O que esta provado
- Fase 0 e 2: DRAFTCAD configura e compila pelo nosso caminho (exit 0), build como card do terminal, cards de sugestao (configurar/compilar/executar o exe).
- Ferramentas C/C++ por tree-sitter (ler, refatorar verbatim, validar, auditar) sem motor novo, ligadas as que ja existiam.
- **Fase 1 (2026-10-06)**: a File API do CMake le os alvos REAIS (ver a arrumacao acima).
- **Fase 3 (2026-10-06)**: `instalar.py` le o catalogo do instalador da Qt (`list` e `search --type package`, ambos XML) e resolve o id do componente que traz cada modulo em falta. Provado: projeto que pede `Qt6::WebSockets` -> modulo em falta detetado -> id `qt.qt6.6100.addons.qtwebsockets` tirado do proprio instalador.
- **Projeto do zero na arvore (2026-10-06)**: ver a seccao propria acima.
- **Presets (2026-10-06)**: ver a seccao propria acima (versao minima declarada, lida pelos dois IDEs).
- **Escolha por linguagem (2026-10-06, `kits.py`)**: a decisao do kit depende do TIPO detetado, porque antes tratava QUALQUER pasta como C++ (pedir os kits do proprio Axio, um projeto Python, respondia "gerador: Visual Studio 17 2022 x64"). Agora `_TIPOS_COMPILADOS` (cmake/msbuild/qmake/make) segue o caminho C++; python/npm/cargo/go saem por `_kit_sem_compilador`, que nomeia a ferramenta da linguagem e diz se esta no PATH; pasta sem projeto conhecido deixa de anunciar gerador e passa a dizer "nao ha kit a escolher". A regra: **a linguagem do projeto decide a ferramenta; o C++ e um caso, nao o default.**
- **Aviso de compilador em falta (2026-10-06, `kits.py:escolher_kit`)**: quando nao ha MSVC nem kit Qt com compilador, a mensagem nomeia como o instalar (`winget install -e --id Microsoft.VisualStudio.BuildTools`, componente `Microsoft.VisualStudio.Component.VC.Tools.x86.x64`). Provado nos dois sentidos (maquina sem MSVC -> mensagem; com MSVC -> gerador Visual Studio 17 2022).

## O que NAO esta provado (e o que bloqueia)
- **A Qt nao deixa instalar nada novo nesta maquina.** O `search` lista 2079 pacotes, mas o `install` recusa selecionar o que nao esteja JA instalado: websockets -> "not found"; `qt.qt6.6120.win64_msvc2022_64` (kit base de versao corrente) -> "not found"; `qt.qt6.6100.addons.qtcharts...` (ja instalado) -> resolve. `--accept-obligations` nao muda nada; `check-updates` so oferece o Qt Creator 20 (730 MB). Por isso a ferramenta cita o instalador em vez de dizer que instalou. O passo seguinte e atualizar o instalador - mas o utilizador decidiu (2026-10-06) que NAO se mexe no Qt agora: o DRAFTCAD e so cobaia e o Qt so se toca quando for o projeto de trabalho. A Qt ficou intacta (53 pacotes, qmake vivo). A ferramenta esta pronta para quando for altura.
- **Depurador: o que falta e SO isto** (medido 2026-10-07). (a) ~~a camada de stack/variaveis na coluna 3~~
  **FEITA a 2026-10-07** (`#panel-col-3-debug` + `painel_depurador.js`, pelo evento novo `debug_estado` e
  por `depurar.estado_do_depurador`; as variaveis do Python passaram a ser recolhidas por um comando
  marcado); (b) os pontos de paragem CONDICIONAIS, que so existem por comando (`bp`); (c) o JS do 6c
  (inspector do Node).
  O resto esta feito e provado: motor (cdb para C++, pdb para Python), botoes de controlo, ficheiro+linha
  a abrir sozinho com a linha acesa, leitura em portugues, AddressSanitizer como configuracao `asan` e,
  desde 2026-10-07, um TOGGLE no menu Ferramentas (abaixo do Modo Inspecionar) que faz o `depurar` em C++
  compilar instrumentado antes de a sessao abrir - nenhuma janela nova (ver a nota do AddressSanitizer).
- Erros do compilador clicaveis: **FEITO** (fecha a Fase 1). MEDIDO a 2026-10-07 em `diagnosticos.analisar`: `main.cpp(6): error C2143: erro de sintaxe: falta ";" antes de "return"` -> ficheiro, linha 6, gravidade e codigo C2143; o caminho com espacos (`C:\Dropbox\2 - Startup\...\main.cpp(14,9)`) tambem resolve, com a coluna. A linha localizada e clicavel no card. O que nao tem localizacao nenhuma nao pode ser clicavel porque nao ha o que abrir (`MSBUILD : error MSB1009: Arquivo de projeto nao existe` -> lista vazia). As mensagens vem localizadas em portugues; os codigos ficam em ingles.
- Pasta solta de `.cpp`/`.h` sem projeto: o EXPLORER ja a arruma, mas o MOTOR (`detetar.py`) ainda cai em "desconhecido" - nao ha caminho de compilacao para so codigo.
- Fase 4 (`.sln` do Tibia: FLAGS por `msbuild -getItem` + retarget 2015->2022 numa copia) e Fase 5 (clangd). O `.sln` JA e lido para a arvore, o que falta e para as flags.
- **`.pro` (qmake)** nao tem leitor; **motores de jogo** (Unreal/Unity) ficam de fora (pipeline proprio).

## Armadilhas medidas (nao repetir)
- No `codemodel` da File API os `projects`/`directories`/`targets` vivem DENTRO de cada configuracao, nao na raiz.
- Os ficheiros gerados na arvore de build ficam DENTRO da pasta do projeto quando o build e in-tree: quem os exclui e a pasta de build absoluta ou o `isGenerated`, nunca o caminho relativo.
- Os `sourceGroups` do CMake ja trazem os nomes dos grupos - nao adivinhar por extensao.
- No XML do `.vcxproj.filters` a tag `<Filter>` tem DOIS significados: a definicao (tem `Include=`) e a atribuicao dentro de cada ficheiro (tem texto). Distinguir pelo atributo, senao le-se a definicao como se fosse o grupo do ficheiro.
- Na rota do explorer, ordenar os grupos por nome destruia a ordem "executavel primeiro" do `arvore.py`. Da mesma familia: a rota usa `entradas_raiz`, e os nos de topo trazem `nivel: "projeto"`; as ENTRADAS devolvidas por `arvore.entradas` podem ser FICHEIROS (`tipo: "file"`) e esses NAO tem `nivel` - quem percorre a arvore tem de testar o `tipo` antes de pedir `nivel` (um KeyError aqui e o sintoma).
- A sondagem que mede um componente sem instalar nada: correr o `install` SEM `--confirm-command` (mostra o resumo e aborta, exit 3, se o componente existir).
- O id da versao nos componentes da Qt concatena major+minor+patch sem zeros: 6.10.0 -> 6100, 6.8.2 -> 682.
- `tool_substituir_lote` compara texto EXATO: o LOG tem acentos, e escrever a ancora sem eles falha o bloco inteiro (nada e gravado).
- Os arquivos de exemplo (DRAFTCAD/ e Projects/) estao no `.gitignore` (2026-10-06): nao entram no repositorio do Axio. O Tibia74.VC.db sozinho tem 178 MB.
- Ao comparar um tipo de biblioteca do CMake, comparar o SUFIXO (`STATIC`), nao o nome do tipo (`STATIC_LIBRARY`): `add_library(L STATIC ...)` saia como "projeto" em vez de "biblioteca estatica" por causa disso.
- **Depuracao: um editor NAO tem de trazer o motor.** O `cdb` (Windows SDK) ja esta na maquina; o que falta e a ponte. E o kit Qt NAO traz depurador nenhum (o `mingw1310_64` nao tem `gdb.exe`) - nao contar com ele.

## Decisoes que continuam de pe
DRAFTCAD fica na raiz como cobaia e trabalha-se a partir do Axio (as ferramentas aceitam `pasta`); nao se move nada no disco (o Qt Creator tambem nao move - a arrumacao e virtual); sem botoes novos (o build usa os cards e a arvore usa o explorer; **e o depurador segue a mesma regra: margem, barra do find e coluna 3, nada de painel novo**); **instalar e autorizado de forma geral (2026-10-06, palavra do utilizador) - o Axio instala sozinho o que faltar, incluindo modulos de Qt; o que continua a nao se fazer sozinho e DESINSTALAR ou atualizar o proprio Qt, que so se toca quando o DRAFTCAD for o projeto de trabalho.** Os projetos de exemplo (DRAFTCAD, Tibia74) sao cobaia de uso GLOBAL: nenhuma ferramenta se faz a medida deles.
