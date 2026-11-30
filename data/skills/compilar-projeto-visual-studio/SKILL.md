---
name: compilar-projeto-visual-studio
description: "Compilar um projeto Visual Studio (.sln/.vcxproj) pelo motor do Axio: os dois toolsets do Tibia74, o retarget v143 e o que trava o build."
author: Axio Coder
---
ESTADO A 2026-10-07 (5a versao: O TIBIA COMPILA NOS DOIS TOOLSETS - no de 2015 como estava, e no de
VS2022 (v143) depois do retarget, que esta FEITO; e o build passou a mostrar o que ja fez).
O motor de projetos compila tambem Visual Studio (.sln/.vcxproj),
nao so CMake. O plano
vive em `src/backend/builds/construir.py:_preparar_msbuild`; quem decide o caminho continua a ser o
projeto (`detetar.detetar` -> tipo `msbuild`). O LOG COMPLETO vive em `LOG_PROJETOS.md`.

## O caminho
- **MSBuild**: `kits._msbuild_do_visual_studio(instalado["msvc"])` procura o `MSBuild.exe` dentro das
  instalacoes que o vswhere ja devolvia (mais recente primeiro; `MSBuild/Current/Bin/amd64/MSBuild.exe`
  antes de `Bin`, e depois `15.0`/`14.0`). Medido nesta maquina: Visual Studio Community 2022,
  17.14.37216.2, `C:\Program Files\Microsoft Visual Studio\2022\Community\MSBuild\Current\Bin\amd64\MSBuild.exe`.
  `kits.escolher_kit` so exige CMake quando o tipo e `cmake` (antes exigia-o sempre) e exige MSBuild
  quando o tipo e `msbuild`.
- **A plataforma vem do PROJETO**: `msbuild.plataforma_do_projeto(pasta)` le os `IncludePath`/`LibraryPath`
  do `.vcxproj` por plataforma (pela `Condition`) e escolhe a que tem caminhos declarados; empate -> x64.
  `construir._plataforma_do_msbuild` normaliza o nome para `x86`/`x64` (`Win32` e `x86` sao a mesma coisa)
  e devolve VAZIO quando o projeto nao declara nada - o menu nao promete o que o projeto nao diz.
- **O menu oferece o que o projeto LIGA (2026-10-07, 3a versao, a pedido do utilizador)**: o item dizia
  `Compilar (x64)` a todos os projetos; depois abriu sempre as duas plataformas com um terceiro nivel
  (`Compilar > x86 [do projeto] | x64 > Debug|Release|ASan`); agora e isto -
  Tibia74 `Compilar (x86)`, DRAFTCAD `Compilar (x64)`, projeto novo sem caminhos `Compilar > x86 | x64`
  (escolha do utilizador, nada marcado), pasta sem projeto `Compilar` sem plataforma.
  MOTIVO MEDIDO: oferecer a plataforma SEM dependencias e oferecer setenta erros `C1083` que nao sao do
  codigo - as configuracoes x64 do Tibia existem mas nao tem caminho nenhum declarado.
  `msbuild.plataformas_do_projeto` le a mesma contagem que `plataforma_do_projeto` (partilhada em
  `_dependencias_por_plataforma`); `construir._plataformas_do_msbuild` normaliza-a e cai no par
  `["x86","x64"]` quando o projeto nao declara nada. `construir.plataformas_do_build` e a rota
  `GET /api/projeto/plataforma` (`{plataforma, plataformas}`) alimentam o rotulo nos dois menus.
- **A plataforma pedida e VALIDADA, nunca ignorada**: `preparar(pasta, configuracao, plataforma)` recusa
  com o motivo o que o projeto nao suporta (`x64` no Tibia -> "Este projeto compila em x86; foi pedido
  x64") e o que nao se reconhece (`arm64` -> "Plataforma 'arm64' desconhecida: use x86 ou x64"). A
  comparacao e pelo NOME NORMALIZADO (`_plataforma_recusada`): comparar o texto cru recusava a propria
  plataforma do projeto, porque o `.vcxproj` diz `Win32` e o menu diz `x86`. ARMADILHA ANTIGA: sem esta
  validacao o `arm64` caia em silencio e compilava a plataforma do projeto - o menu dizia uma coisa e o
  build fazia outra.
- **Caminhos mortos ditos antes**: `msbuild.caminhos_de_dependencia(pasta)` devolve
  `{"include", "lib", "em_falta"}` e a `preparar` poem uma NOTA no plano quando ha pastas que ja nao
  existem, nomeando a raiz comum. E o que troca setenta erros `C1083` por uma linha.
- **O toolset do projeto e lido ANTES de compilar**: `msbuild.toolsets_do_projeto(pasta)` le os
  `<PlatformToolset>` do `.vcxproj` (mais do que um quando muda por configuracao) e
  `kits.toolset_instalado(nome)` diz onde esta o compilador dele - o v140 pelo registo do VS2015, o
  v141+ pelas ferramentas MSVC das instalacoes que o vswhere devolve (`_TOOLSET_POR_FAMILIA`: v140->14.0,
  v141->14.1, v142->14.2, v143->14.3/14.4). O plano ganha uma nota ("Toolset v140: compila com o
  compilador de Visual Studio 2015 (14.0) em D:/Jogos e programas/VS2015/VC") ou o aviso de que ele nao
  esta nesta maquina - o MSBuild para ANTES de compilar quando o toolset falta. Um nome de familia
  desconhecida (`v999`) fica em SILENCIO: melhor nao dizer nada do que afirmar que falta. Pelo mesmo
  motivo, `kits.escolher_kit` deixou de anunciar "Compilador MSVC 14.44..." num projeto do Visual Studio:
  nesses quem manda e o toolset, e a nota contradizia-a. MOTIVO: eu tinha dito ao utilizador que o `v140`
  nao existia, sem o medir.
- Configuracao: `debug` -> `/p:Configuration=Debug`, `release` -> `Release`. `pasta_build` e a propria
  pasta do projeto (o `exe_produzido` acha o executavel por mtime).
- **As propriedades do VS vivem TODAS no `.vcxproj`** (medido linha a linha no Tibia74):
  `PreprocessorDefinitions` no `<ClCompile>` (84/107), `AdditionalDependencies` no `<Link>` (88/112),
  `IncludePath`/`LibraryPath` em PropertyGroups com Condition (66-77). A checkbox "Inherit from parent
  or project defaults" e o `%(...)`/`$(...)` escrito no FIM do valor, nao um atributo. Os valores
  herdados (`kernel32.lib`...) NAO estao no ficheiro - vem do `Microsoft.Cpp.props` (linha 53). Por
  isto o Axio nao precisa de janela nenhuma de propriedades: o MSBuild le o ficheiro e herda tudo.
  ARMADILHA: este projeto usa `IncludePath`/`LibraryPath` (as de "VC++ Directories"), NAO
  `AdditionalIncludeDirectories`/`AdditionalLibraryDirectories` - sao campos diferentes do VS.
- **O que falta deste caminho**: o `asan` num `.sln`. A flag `/fsanitize=address` teria de ser escrita
  no projeto, ou injetada por um `.props` com `ForceImportBeforeCppTargets`. Por agora o `preparar`
  RECUSA o `asan` num `.sln` com esse motivo, em vez de compilar sem sanitizador e dizer que o ligou.
  O retarget do Tibia para o VS2022 esta FEITO - ver a seccao propria abaixo.
- **O build conta o que ja fez (barra de progresso, 2026-10-07)**: `FATIA_PROGRESSO_PROCESSO` baixou de
  10s para 2s, o passo de vigia e de 0.25s e o evento `executing` leva `pid`, `decorrido` e `progresso`
  (0..1 ou None) alem do texto. `process._progresso_do_log` le o proprio log, pela ordem: os ficheiros ja
  compilados contra os que a linha de comando do `CL.exe` mandou compilar (a linha do CL e a unica que tem
  >=3 ficheiros de codigo e `.exe`, e os LOTES SOMAM-SE quando o .sln tem mais de um projeto - antes o
  segundo reiniciava a contagem e, como o frontend ignora descidas, a barra congelava); senao `[N/M]`
  (ninja, make); senao a ultima percentagem da saida (`(99.3%)` do LTCG).
  **SEM numero nenhum entra a FASE** (`process._fase_anunciada`), um degrau por fase: `ClCompile:` 0.05,
  `Link:` 0.60, `Generating code` 0.90, `Finished generating code` 0.98; e, numa instalacao, `Collecting`
  0.15, `Downloading` 0.35, `Installing collected packages` 0.80, `Successfully installed` 1.0 - as cinco
  linhas do pip foram MEDIDAS com um `pip install --target`. Sem isto um build com tudo ja compilado
  (o `ClCompile: Todas as saidas estao atualizadas.`) nao tinha numero nenhum durante quase todo o tempo.
  A barra vive em `#term-progresso` > `.term-progresso-trilho` > `#term-progresso-fill` (index.html),
  no rodape do terminal por cima do input, recolhe com o truque `grid-template-rows 0fr->1fr` (medido:
  6px de altura, 12px de respiro, LARGURA = a do input, preenchimento a 37.5% = 220.5px de 588), e quem a
  pinta e `terminal_cards._pintarBarra` (chamada por `_aplicarEstado` e `_atualizarVazio`), alimentada por
  `terminal_cards.progressoDoProcesso(data)` a partir do `handleSSE` de workspace.js. O valor e
  MONOTONICO (nunca recua) e o teto e 0.99 enquanto o processo corre.
  **NUNCA VARRER**: a barra aparece so quando ha valor - sem valor medido ela RECOLHE, em vez de animar
  de um lado para o outro. O `term-progresso-indeterminado` e o `@keyframes term-progresso-correr` foram
  apagados (pedido explicito do utilizador: "quero barra de progresso real q vai se preenchendo", "n q
  fique passando uma barra azul de um lado para o outro"). O que a Microsoft diz, verificado: o MSBuild
  NAO tem progresso numerico - o TerminalLogger reescreve linhas com ANSI e a equipa do MSBuild fala de
  "progress reporting" como trabalho FUTURO. O limite real e a granularidade: 72 ficheiros em ~3m30 dao
  ~1.3% a cada ~3s, e durante o LTCG o linker fica calado ~55s (a barra fica nos 90%, que e o estado
  verdadeiro, e o rotulo do card diz "Generating code").
  **A barra diz que esta viva** (2026-10-07, pedido explicito): quando o progresso estagna mais de
  `PULSO_MS` de 4s, `terminal_cards._reiniciarPulso` poe a classe `term-progresso-lento` e o fill PULSA
  (keyframe `term-progresso-pulso`, opacidade 1 -> 0.45 -> 1 em 1.6s, com `prefers-reduced-motion` a
  desligar). Um valor novo cancela (`_pararPulso`) e o pulso NUNCA entra enquanto ha avanco - provado
  com as funcoes do disco: 9 reinicios seguidos de 0.42s e a classe nunca aparece, 1 reinicio com espera
  de 4.2s e ela aparece. Passar o rato mostra a percentagem arredondada num balao (`#term-progresso-dica`,
  que reusa a classe `.balao` do projeto) - o hover e CSS puro (`.term-progresso-visivel:hover`) e a area
  de toque e alargada por um `::after` de -6px em cima e em baixo, porque a barra tem 6px de altura e
  acertar nela com o rato era dificil. MEDIDO com o CSS real: balao w=42.8 h=26 a y=6, centro a 351.5 =
  metade exata dos 703 do input, 8px acima da barra. O pulso foi medido com o keyframe congelado a 50%
  (`animation-delay:-0.8s; animation-play-state:paused`): o azul pinta `#3b5b8f` em vez de `#3b82f6` -
  a mistura de 0.45 de azul sobre o trilho, exatamente a esperada (0.45*59+0.55*58 = 58).
- **O texto do progresso e para ler (2026-10-07)**: `process._texto_de_progresso` deixou de ser
  `C:\...\MSB - 310s de 3000s | ultima linha: Finished generatin...` e passou a ser
  `MSBuild.exe - 5m11s | Generating code`. `_rotulo_do_comando` corta no primeiro `.exe` (NAO por
  espacos: um caminho com espacos sem aspas - `D:\Jogos e programas\...` - partido por espacos dava
  "Jogos"), `_duracao` escreve `45s`/`5m11s`/`1h02m` e `_ultima_linha_legivel` escolhe a ultima linha
  que se le, saltando as monstruosas (a do CL.exe com 72 ficheiros). O teto do timeout saiu do texto.

## O Tibia74 (docs/projetos/Tibia74/Projects) - DEPENDENCIAS REAPONTADAS a 2026-10-07
1. `.sln` de VS2015: `PlatformToolset v140` (linhas 30/36/43/49), `WindowsTargetPlatformVersion 8.1`,
   aplicacao, `CharacterSet MultiByte`, 72 fontes e 81 cabecalhos. Tem `Debug\` e `Release\` ja com
   binarios de 2026-09-25. O `.sln` declara as plataformas de SOLUCAO `x86` e `x64`, mapeadas para
   `Win32` e `x64` do projeto.
2. **COMPILA (2026-10-07, a prova que faltava)**: depois de reapontadas as dependencias, o build correu
   de ponta a ponta pelo Axio - `"MSBuild.exe" "...\Tibia74.sln" /t:Build /m /p:Configuration=Release
   /p:Platform=x86` -> **0 avisos, 0 erros, 5m11s**, 72 ficheiros compilados e 23.913 funcoes ligadas,
   com o `Release\Tibia74.exe` a sair novo. O compilador usado foi o de 2015
   (`D:\Jogos e programas\VS2015\VC\bin\CL.exe`) com o SDK 8.1 - o toolset que o projeto declara, nao o
   do 2022. ANTES de reapontar, o build morria em
   `otpch.h(21): fatal error C1083: Cannot open include file: 'libxml/xmlmemory.h'`, 72 vezes (uma por
   ficheiro): o `otpch.h` e o cabecalho que quase todo o ficheiro inclui, logo nem um erro de codigo
   chegava a aparecer. Fica o aviso: o que aqui esteve escrito antes ("correu 37 s e invocou o cl.exe
   ficheiro a ficheiro") era FALSO. O que NAO se toca: `Release\` e a pasta onde o MSBuild escreve (o
   projeto nao declara `OutDir`/`IntDir` nem `PostBuildEvent`), e `Release\TESTE\` - com o `data\`, o
   `config.lua` e o `Start Serv.bat` - e uma pasta do utilizador que a compilacao nao toca.
6. **A PASTA MUDOU DE CASA (2026-10-07, arrumacao do utilizador)**: o projeto saiu de `Projects/Tibia74`
   (raiz do Axio) para `docs/projetos/Tibia74/Projects`, e o servidor que corre ficou ao lado, em
   `docs/projetos/Tibia74/Servidor` (nome de agora; chamava-se `Release` e foi o UTILIZADOR que o
   renomeou a 2026-10-07). A troca foi MEDIDA como segura: nenhum ficheiro referencia o nome da pasta
   (`Start Serv.bat` corre `Tibia74.exe` por caminho relativo, o `config.lua` nao tem um unico caminho,
   o `.sln` aponta para `Tibia74.vcxproj` na MESMA pasta) e os `Release` que restam no `.sln`/`.vcxproj`
   sao nomes de configuracao do VS - os de `src\game.cpp` sao codigo (`ToReleaseThings`). Vantagem do
   nome novo: `Release` esta em `_DIRS_FORA_DA_LISTAGEM`, logo o proprio Axio escondia a pasta do
   servidor como se fosse lixo de build. O `tutor.txt` ao lado dizia `Release` em 3 sitios (onde copiar
   o exe, onde abrir o mapa) e foi corrigido para `Servidor`. Unico caminho absoluto que sobra nos
   ficheiros do servidor: o `mysqldump` do `backup.bat` (`D:\Programas\xampp\mysql\bin`), que aponta
   para um xampp FORA do backup. (`Tibia74.exe`, as 5 dlls, `data\` com 169 MB de `.otbm`, `nova.sql`,
   `xampp\htdocs`). MEDIDO com o MSBuild real (`-getProperty:OutDir` no `.vcxproj`): o build escreve em
   `docs/projetos/Tibia74/Projects/Release\` (`TargetPath` = `...\Projects\Release\Tibia74.exe`) - agora
   cai numa pasta IRMA do servidor, nunca dentro dela. `docs/projetos/` esta no `.gitignore` (regra unica
   que substituiu as antigas `DRAFTCAD/` e `Projects/`); `git check-ignore` confirma os dois projetos
   inteiros ignorados e `git status` deixou de os ver (0 linhas). Efeito colateral medido: `detetar` do
   Axio continua `python` (por `requirements.txt`), `plataformas_do_build` do Axio continua `[]` e
   `arvore.entradas_raiz` continua vazio - o `.sln` e o `CMakeLists.txt` enterrados em `docs/` NAO fazem
   o Axio passar por projeto C++. O guarda `_e_de_outro_projeto` (`tools/git.py`) foi PROVADO com uma
   sonda: uma pasta nova com `.sln`+`.vcxproj` na raiz e apanhada pelo `git diff --cached --name-only`
   (mesmo com o `status --short` a colapsar a pasta num so nome) e o commit e recusado com motivo
   `alheio` - o `.gitignore` e a primeira linha de defesa, o guarda e a segunda.
3. **O problema eram as dependencias**: o `.vcxproj` apontava para `D:\OTSERV\REBUILD\libs\<lib>`
   (lua-5.1.5, libxml2_2-9-1-2, zlib-1.2.3.4, sqlite-autoconf-3071700, boost_1_86_0, iconv_1.16,
   mysql-connector-c-6.1.6-win32) e essa pasta NAO existe nesta maquina.
4. **REAPONTADO (decisao do utilizador, 2026-10-07): o projeto APONTA para onde as libs estao, nao se
   copiou nada.** O prefixo foi trocado no `Tibia74.vcxproj` para `D:\Dropbox\2 - Startup\TIBIA OT\REBUILD\libs`
   - 28 ocorrencias, as 14 pastas das quatro linhas de caminhos (Debug|Win32 e Release|Win32). MEDIDO
   depois da troca: 7 includes + 7 libs lidos, `em_falta: []` (todos os 14 existem). Nem o `.sln` nem o
   `.vcxproj.user` tinham caminho para o sitio velho (varridos com `tool_pesquisar_no_projeto`).
   Detalhe que engana: os `.lib` do lua, libxml2, zlib e sqlite estao na RAIZ da pasta (nao em `lib\`),
   que e onde o projeto os vai buscar.
5. **O toolset `v140` (VS2015) ESTA instalado** - correcao de 2026-10-07: o que aqui estava escrito
   (que nao existia) era FALSO, e a frase nasceu de olhar so para as instalacoes recentes. O compilador
   vive em `D:\Jogos e programas\VS2015\VC`, achado pelo registo
   `HKLM\SOFTWARE\Wow6432Node\Microsoft\VisualStudio\14.0\Setup\VC @ProductDir` - que e exactamente o
   caminho que o `Microsoft.Cpp.Common.props` (linhas 54-57) le para resolver o v140. Medido: `bin\cl.exe`,
   `c1.dll`, `c1xx.dll`, `c2.dll` e `lib\` la estao, e o SDK 8.1 que o projeto pede
   (`WindowsTargetPlatformVersion 8.1`) tambem (`C:\Program Files (x86)\Windows Kits\8.1\`). O 14.44 do
   2022 e o 14.29 do 2019 sao de OUTROS toolsets (v143/v142) e nao servem este projeto. Logo: o build
   como esta tem tudo o que precisa; o retarget para 2022 continua a ser um passo a parte, feito depois.
   ORDEM COMBINADA COM O UTILIZADOR: primeiro compilar como esta (so com as dependencias reapontadas);
   so se isso correr e que se faz o retarget para 2022, e entao ele abre no Visual Studio para conferir
   que os dois caminhos concordam.

## Provas desta rodada (2026-10-07, 3a parte)
- 18 casos em processo novo: `plataformas_do_build` -> Tibia `['x86']`, DRAFTCAD `['x64']`, projeto novo
  `['x86','x64']` com `plataforma` vazio, pasta vazia `[]`, Axio `[]`; `_plataforma_recusada` recusa o
  `x64` no Tibia e o `arm64`, aceita o `x86` no Tibia e no projeto novo; `_preparar_msbuild` do Tibia
  (sem plataforma vinda do menu) produz `/p:Platform=x86 /p:Configuration=Release`.
- Menu montado com as funcoes reais do disco num DOM falso: Tibia -> 1 cabecalho `Compilar (x86)` com 3
  configuracoes e NENHUMA escolha de plataforma; DRAFTCAD -> `Compilar (x64)`; projeto novo -> 3
  cabecalhos (raiz + x86 + x64), sem nota quando nada esta decidido e com a nota `do projeto` numa.
- 90 rotas, 0 avarias; imports limpos (py e js); 0 clones; sintaxe OK.
- Toolset (2026-10-07, 4a parte): Tibia -> `['v140']` e a pasta `D:/Jogos e programas/VS2015/VC`; v142 ->
  `C:/Program Files (x86)/Microsoft Visual Studio/2022/BuildTools/VC/Tools/MSVC/14.29.30133`; v143 ->
  `C:/Program Files/Microsoft Visual Studio/2022/Community/VC/Tools/MSVC/14.44.35207`; v141 (familia
  conhecida, ausente) -> pasta vazia + aviso; `v999`, vazio e `None` -> silencio; DRAFTCAD (cmake) sem
  nota. O plano do Tibia passou a sair so com a nota do MSBuild e a do toolset (a linha "Compilador MSVC
  14.44..." desapareceu dele).

## O RETARGET DO TIBIA74 PARA O VS2022 (feito a 2026-10-07)
- O que mudou no `Tibia74.vcxproj`: `<PlatformToolset>v140</PlatformToolset>` -> `v143` (4 sitios, um
  por configuracao) e `<WindowsTargetPlatformVersion>8.1</WindowsTargetPlatformVersion>` -> `10.0`. No
  `.sln`, o cabecalho passou a `# Visual Studio Version 17` / `VisualStudioVersion = 17.14.37216.2`
  (cosmetico - o VS2022 abre o formato 12.00 na mesma, mas assim nao pergunta nada).
- PROVA: `tool_gerir_projeto(construir, release)` -> **0 erros, 1 aviso, 6m42s**, os 72 ficheiros, com
  o `CL.exe` 14.44.35207 do VS2022 Community e o SDK 10, e o
  `docs/projetos/Tibia74/Projects/Release/Tibia74.exe` (1,46 MB) a sair novo. O unico aviso era o
  `C4319` em `luascript.cpp(7404)`, ja corrigido na fonte (ver a seccao do aviso, abaixo).
- **O BOOST FOI O UNICO OBSTACULO, e a razao vale a pena saber**: as bibliotecas do
  `libs/boost_1_86_0/stage/lib` sao TODAS `vc140` (atomic, chrono, date_time, filesystem, regex,
  system, thread). O `auto_link.hpp` do boost gera o nome da lib a partir do toolset (`vc143`) e o link
  morria em `LNK1104: nao e possivel abrir 'libboost_thread-vc143-mt-x32-1_86.lib'`.
  - Tentativa 1, FALHADA (e vale como licao): `BOOST_LIB_TOOLSET=vc140` como token. Esse macro e usado
    DENTRO de um `#pragma comment(lib, ...)`, e ali um nome tem de ser uma STRING - o pragma sai
    invalido, o compilador avisa (`C4083: esperado ')'`) e a lib NUNCA e ligada (sobram 4 `LNK2001` de
    `boost::thread`: detach, start_thread_noexcept, ~thread_data_base). Se algum dia se usar este
    macro, tem de ser `BOOST_LIB_TOOLSET="vc140"`, com aspas.
  - Solucao ADOTADA: `BOOST_ALL_NO_LIB` no `PreprocessorDefinitions` (desliga o auto-link) e as 6 libs
    escritas a mao no `AdditionalDependencies` de cada configuracao do Win32, com os nomes REAIS do
    disco: `libboost_thread-vc140-mt-x32-1_86.lib` (+ chrono, date_time, atomic, system, regex) no
    Release, e as mesmas com `-mt-gd-x32-` no Debug. Fica a vista nas property pages do VS (Linker >
    Input > Additional Dependencies) e serve os dois toolsets, porque o nome nao depende do
    compilador. O `libboost_filesystem` ficou de fora: o codigo nao o inclui (varrido com o
    `tool_pesquisar_no_projeto` pelos `#include <boost/...>`).
  - Isto NAO e remendo silencioso: a Microsoft garante compatibilidade binaria entre os toolsets
    v140/v141/v142/v143 (VS2015 a VS2022), logo ligar boost compilado a vc140 com codigo compilado a
    v143 e suportado. Fica por fazer, se algum dia se quiser, REcompilar o boost com v143
    (`bootstrap.bat vc143` + `b2 --with-thread --with-chrono --with-date_time --with-atomic
    --with-system --with-regex link=static runtime-link=shared threading=multi address-model=32`) e
    tirar o `BOOST_ALL_NO_LIB` - e trabalho a parte na pasta de libs partilhada, que nao foi pedido.
- Ponto de retorno: `afb52a6` e o estado ANTES do retarget (v140 + SDK 8.1), `09128a0` e o retarget e
  `f7be586` o build limpo, no repositorio que vive em `docs/projetos/Tibia74/.git`. Voltar atras e
  `git -C docs/projetos/Tibia74 checkout afb52a6 -- Projects`.

## O AVISO C4319, CORRIGIDO NA FONTE (2026-10-07)

O build do VS2022 saiu com 1 aviso e o utilizador nao aceita avisos: quer compilacao limpa, sem
suprimir nada. O aviso era `luascript.cpp(7404): warning C4319: '~': estendendo com zeros 'uint32_t'
para 'lua_Number' de tamanho maior`.

A doc oficial diz o que ele e: "the result of the `~` operator is unsigned and then zero-extended when
it is converted to a larger type ... could lead to unexpected operation results"
(https://learn.microsoft.com/en-us/cpp/error-messages/compiler-warnings/compiler-warning-level-1-c4319).
Nao era ruido: era uma conversao implicita que o compilador nao sabe que e intencional.

O codigo era `uint32_t number = (uint32_t)popNumber(L); lua_pushnumber(L, ~number);`. Passou a
`uint32_t inverted = ~number; lua_pushnumber(L, static_cast<lua_Number>(inverted));` - o complemento
fecha primeiro num `uint32_t` e a ida para `lua_Number` e explicita. O valor empurrado para o Lua e
IDENTICO (so a conversao deixou de ser implcita). Prova: build a **0 avisos, 0 erros, 20,4s**, com o
`Release\Tibia74.exe` a sair novo.

ARMADILHA MEDIDA: este `.cpp` NAO esta em UTF-8 - tem bytes cp1252 (0xC7 = 'C' cedilhado) e o
`tool_substituir_texto` recusa-o com "'utf-8' codec can't decode byte 0xc7". A edicao fez-se em BYTES
(LER binario, trocar o bloco, GRAVAR binario) e provou-se que nao corrompeu nada: prefixo e sufixo
intactos, contagem de bytes nao-ASCII igual antes e depois, +57 bytes. Devia ser assim em qualquer
ficheiro legado deste projeto.

## Armadilhas
- O `IncludePath` do projeto e escrito em PropertyGroups com `Condition` por configuracao|plataforma: a
  plataforma das dependencias so se ve lendo a condicao - e e o que decide onde o build tem chance.
- Nao serve semear a variavel de ambiente `INCLUDE`/`LIB` para "corrigir" caminhos: os targets do VC
  escrevem-nas a partir do `IncludePath`, e o que la estiver e substituido.
- `_texto_plano` fazia `plano["escrita"]` a seco - qualquer plano sem preset (o do MSBuild) rebentava
  com KeyError. Passou a `plano.get("escrita") or {}`.
- O plano dizia "shaders: glslc encontrado" em QUALQUER projeto so porque o glslc esta instalado: passou
  a so o dizer quando e o projeto que compila shaders (`_compila_shaders`).
- Um teste que conta classes no HTML tem de contar a classe EXACTA: `titulo-grupo` casa tambem dentro de
  `titulo-grupo-corpo`, e a contagem sai ao dobro. Custou duas corridas de prova erradas.
